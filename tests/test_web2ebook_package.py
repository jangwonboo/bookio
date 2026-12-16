"""Check that the web2ebook skill package is self-contained and book-free."""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from package_skill import WEB2EBOOK_FILES, VERSIONS


class Web2EbookPackageTests(unittest.TestCase):
    def test_allowlist_and_isolated_build(self) -> None:
        archive = ROOT / "dist" / f"web2ebook-{VERSIONS['web2ebook']}.skill"
        self.assertEqual(archive.read_bytes(), archive.with_suffix(".zip").read_bytes())
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            with ZipFile(archive) as zipfile:
                self.assertIsNone(zipfile.testzip())
                self.assertEqual(set(zipfile.namelist()), {f"web2ebook/{p}" for p in WEB2EBOOK_FILES})
                self.assertFalse(any(part in {"captures", "pdfs", "output", "work", ".venv"}
                                     for name in zipfile.namelist() for part in Path(name).parts))
                for member in zipfile.namelist():
                    self.assertEqual(zipfile.read(member), (ROOT / "skills" / member).read_bytes())
                zipfile.extractall(work)
            reviewed = work / "tiny.md"
            reviewed.write_text("# Tiny book\n\nOne paragraph with *emphasis*.\n", encoding="utf-8")
            result = subprocess.run([sys.executable, str(work / "web2ebook/scripts/build_ebook.py"),
                                     "--markdown", str(reviewed), "--output-dir", str(work / "output"),
                                     "--title", "Tiny book", "--basename", "tiny"],
                                    capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue((work / "output/tiny.epub").is_file())
            self.assertTrue((work / "output/tiny.txt").is_file())


if __name__ == "__main__":
    unittest.main()
