"""End-to-end checks for the reusable web-reader extraction skill."""

from __future__ import annotations

import io
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest
from xml.etree import ElementTree as ET
from zipfile import ZIP_STORED, ZipFile

from PIL import Image, ImageDraw
from pypdf import PdfReader


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "skills" / "web2ebook" / "scripts"


class Web2EbookTests(unittest.TestCase):
    def test_offline_viewport_crop_excludes_controls_and_checks_scale(self) -> None:
        # Native 1.25x viewport with red top/bottom controls and a green renderer.
        image = Image.new('RGB', (125, 150), 'red')
        ImageDraw.Draw(image).rectangle((13, 25, 112, 124), fill=(0, 180, 0))
        png = io.BytesIO()
        image.save(png, format='PNG')
        geometry = {'viewport': [100, 120], 'pixelScale': 1.25,
                    'clip': {'x': 10, 'y': 20, 'width': 80, 'height': 80}}
        command = [sys.executable, str(SCRIPTS / 'crop_viewport.py'), '--geometry']
        result = subprocess.run(command + [json.dumps(geometry)], input=png.getvalue(), capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        with Image.open(io.BytesIO(result.stdout)) as cropped:
            self.assertEqual(cropped.size, (100, 100))
            self.assertEqual(cropped.format, 'JPEG')
            for r, g, b in cropped.getdata():
                self.assertLess(r, 5)
                self.assertGreater(g, 175)
                self.assertLess(b, 5)
        geometry['pixelScale'] = 1
        wrong_scale = subprocess.run(command + [json.dumps(geometry)], input=png.getvalue(), capture_output=True)
        self.assertNotEqual(wrong_scale.returncode, 0)
        self.assertIn(b'scale changed', wrong_scale.stderr)
        geometry['clip']['y'] = 60
        outside = subprocess.run(command + [json.dumps(geometry)], input=png.getvalue(), capture_output=True)
        self.assertNotEqual(outside.returncode, 0)
        self.assertIn(b'fit inside', outside.stderr)

    def run_script(self, name: str, *args: object) -> None:
        result = subprocess.run([sys.executable, str(SCRIPTS / name), *map(str, args)],
                                capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_dom_draft_crop_and_epub(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            screens = root / "screens"
            text = root / "visible-text"
            screens.mkdir()
            text.mkdir()
            for number, color in ((1, "red"), (2, "blue")):
                Image.new("RGB", (64, 90), color).save(screens / f"{number:03}.png")
            (text / "001.md").write_text("# Example\n\nFirst *styled* paragraph.\n", encoding="utf-8")
            (text / "002.txt").write_text("Second paragraph.\n", encoding="utf-8")
            draft = root / "draft"
            self.run_script("draft_ocr.py", "--screens", screens, "--text-dir", text,
                            "--output", draft)
            report = json.loads((draft / "extraction.json").read_text(encoding="utf-8"))
            self.assertEqual([p["text_source"] for p in report["pages"]],
                             ["visible-dom-reviewed-markdown", "visible-dom-plain-text"])
            self.assertIn("First *styled* paragraph", (draft / "draft.md").read_text(encoding="utf-8"))

            regions = root / "regions.json"
            regions.write_text(json.dumps({"images": [{"screen": 1, "name": "figure",
                                                       "box": [4, 5, 44, 65], "alt": "Red figure"}]}), encoding="utf-8")
            images = root / "images"
            self.run_script("crop_images.py", "--screens", screens, "--regions", regions,
                            "--output-dir", images)
            with Image.open(images / "001-figure.png") as image:
                self.assertEqual(image.size, (40, 60))
                self.assertEqual(image.getpixel((0, 0)), (255, 0, 0))

            reviewed = root / "reviewed.md"
            reviewed.write_text("# Example\n\nA **bold** and *italic* paragraph.\n\n"
                                "## First section\n\n- First item\n- Second item\n\n"
                                "> A quotation.\n\n![Red figure](images/001-figure.png)\n",
                                encoding="utf-8")
            output = root / "ebook"
            self.run_script("build_ebook.py", "--markdown", reviewed, "--output-dir", output,
                            "--title", "Example", "--author", "Test Author", "--basename", "example",
                            "--cover", images / "001-figure.png")
            md = (output / "example.md").read_text(encoding="utf-8")
            links = re.findall(r"!\[[^]]*\]\(([^)]+)\)", md)
            self.assertEqual(len(links), 1)
            self.assertTrue((output / links[0]).is_file())
            self.assertTrue((output / "example.txt").is_file())
            self.assertTrue((output / "example.html").is_file())
            epub = output / "example.epub"
            preview = (output / "example.html").read_text(encoding="utf-8")
            self.assertIn('<html xmlns="http://www.w3.org/1999/xhtml"', preview)
            self.assertIn("<p>", preview)
            self.assertNotIn("<ns0:", preview)
            with ZipFile(epub) as archive:
                self.assertIsNone(archive.testzip())
                self.assertEqual(archive.namelist()[0], "mimetype")
                self.assertEqual(archive.infolist()[0].compress_type, ZIP_STORED)
                self.assertEqual(archive.read("mimetype"), b"application/epub+zip")
                content = ET.fromstring(archive.read("EPUB/text.xhtml"))
                self.assertIn('<html xmlns="http://www.w3.org/1999/xhtml"',
                              archive.read("EPUB/text.xhtml").decode("utf-8"))
                self.assertNotIn("<ns0:", archive.read("EPUB/text.xhtml").decode("utf-8"))
                nav = ET.fromstring(archive.read("EPUB/nav.xhtml"))
                package = ET.fromstring(archive.read("EPUB/content.opf"))
                x = {"x": "http://www.w3.org/1999/xhtml", "opf": "http://www.idpf.org/2007/opf"}
                ids = {e.attrib["id"] for e in content.iter() if "id" in e.attrib}
                links = [e.attrib["href"] for e in nav.findall(".//x:a", x)]
                self.assertEqual(len(links), 2)
                self.assertTrue(all(link.split("#")[1] in ids for link in links))
                self.assertEqual(len(content.findall(".//x:strong", x)), 1)
                self.assertEqual(len(content.findall(".//x:em", x)), 1)
                self.assertEqual(len(content.findall(".//x:blockquote", x)), 1)
                self.assertEqual(len(content.findall(".//x:li", x)), 2)
                self.assertEqual(len(package.findall(".//opf:manifest/opf:item", x)), 4)
                image = content.find(".//x:img", x)
                self.assertIsNotNone(image)
                self.assertIn("EPUB/" + image.attrib["src"], archive.namelist())
            plain = (output / "example.txt").read_text(encoding="utf-8")
            self.assertEqual(plain.count("First item"), 1)
            self.assertIn("[Image: Red figure]", plain)

    def test_rejects_image_outside_asset_root(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            (root / "inside").mkdir()
            Image.new("RGB", (3, 3), "red").save(root / "secret.png")
            source = root / "inside" / "reviewed.md"
            source.write_text("# Example\n\n![secret](../secret.png)\n", encoding="utf-8")
            output = root / "ebook"
            result = subprocess.run([sys.executable, str(SCRIPTS / "build_ebook.py"),
                                     "--markdown", str(source), "--output-dir", str(output),
                                     "--title", "Example"], capture_output=True, text=True, encoding="utf-8")
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(output.exists())

    def test_visible_screen_pdf_build_and_incomplete_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            for index, color in ((1, "red"), (2, "blue")):
                Image.new("RGB", (120, 160), color).save(root / f"{index:04}.png")
            manifest = root / "manifest.json"
            data = {"title": "Sample", "control_method": "visible-desktop",
                    "expected_pages": 2, "capture_width": 120, "capture_height": 160,
                    "pages": [{"index": i, "file": f"{i:04}.png"} for i in (1, 2)]}
            manifest.write_text(json.dumps(data), encoding="utf-8")
            output = root / "sample.pdf"
            qa = root / "qa"
            self.run_script("build_image_pdf.py", "--manifest", manifest, "--output", output,
                            "--qa-dir", qa, "--dpi", 200)
            reader = PdfReader(output)
            self.assertEqual(len(reader.pages), 2)
            self.assertAlmostEqual(float(reader.pages[0].mediabox.width), 43.2)
            self.assertAlmostEqual(float(reader.pages[0].mediabox.height), 57.6)
            self.assertTrue((qa / "verification.json").is_file())
            before = output.read_bytes()
            again = subprocess.run([sys.executable, str(SCRIPTS / "build_image_pdf.py"),
                                    "--manifest", str(manifest), "--output", str(output),
                                    "--qa-dir", str(qa)], capture_output=True, text=True)
            self.assertNotEqual(again.returncode, 0)
            self.assertEqual(output.read_bytes(), before)
            data["complete"] = False
            manifest.write_text(json.dumps(data), encoding="utf-8")
            incomplete = subprocess.run([sys.executable, str(SCRIPTS / "build_image_pdf.py"),
                                         "--manifest", str(manifest), "--output", str(root / "bad.pdf"),
                                         "--qa-dir", str(root / "bad-qa")], capture_output=True, text=True)
            self.assertNotEqual(incomplete.returncode, 0)
            self.assertFalse((root / "bad.pdf").exists())


if __name__ == "__main__":
    unittest.main()
