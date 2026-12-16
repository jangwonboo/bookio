"""Run the installed-style Kindle package using synthetic images only."""
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from package_skill import WEB2EBOOK_FILES, VERSIONS


class KindleSkillTests(unittest.TestCase):
    def test_isolated_build_and_preservation(self):
        archive = ROOT / 'dist' / f'web2ebook-{VERSIONS["web2ebook"]}.skill'
        self.assertEqual(archive.read_bytes(), archive.with_suffix('.zip').read_bytes())
        with tempfile.TemporaryDirectory(prefix='kindle-skill-test-') as directory:
            work = Path(directory)
            with zipfile.ZipFile(archive) as z:
                self.assertIsNone(z.testzip())
                self.assertEqual(set(z.namelist()), {f'web2ebook/{p}' for p in WEB2EBOOK_FILES})
                for member in z.namelist():
                    self.assertEqual(z.read(member), (ROOT / 'skills' / member).read_bytes())
                z.extractall(work)
            pages = []
            for i in range(1, 3):
                im = Image.new('RGB', (812, 1113), 'white')
                draw = ImageDraw.Draw(im)
                draw.rectangle((0, 0, 811, 1112), outline='black', width=3)
                draw.rectangle((20, 60, i * 200, 350), fill='#246a90')
                path = work / f'{i}.jpg'
                im.save(path, quality=93)
                pages.append({'index': i, 'file': path.name})
            manifest = work / 'manifest.json'
            manifest.write_text(json.dumps({'expected_pages': 2, 'capture_width': 812,
                                           'capture_height': 1113, 'pages': pages}), encoding='utf-8')
            script = work / 'web2ebook/scripts/build_kindle_pdf.py'
            output = work / 'book.pdf'
            command = [sys.executable, str(script), '--manifest', str(manifest),
                       '--output', str(output), '--qa-dir', str(work / 'qa')]
            result = subprocess.run(command, cwd=work, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            report = json.loads((work / 'qa/verification.json').read_text())
            self.assertEqual(report['canvas_equivalent_pixels'], [900, 1200])
            self.assertEqual(report['dpi'], 200)
            reader = PdfReader(output)
            for page, entry in zip(reader.pages, pages):
                self.assertEqual(tuple(page.mediabox), (0, 0, 324, 432))
                image = next(iter(page['/Resources']['/XObject'].values())).get_object()
                self.assertEqual(image.get_data(), (work / entry['file']).read_bytes())
            before = hashlib.sha256(output.read_bytes()).hexdigest()
            repeated = subprocess.run(command, cwd=work, capture_output=True, text=True)
            self.assertNotEqual(repeated.returncode, 0)
            self.assertIn('Output already exists', repeated.stderr)
            self.assertEqual(hashlib.sha256(output.read_bytes()).hexdigest(), before)
            # A partial capture must not become a final PDF.
            data = json.loads(manifest.read_text())
            data['expected_pages'] = 3
            manifest.write_text(json.dumps(data))
            command[command.index('--output') + 1] = str(work / 'incomplete.pdf')
            command[command.index('--qa-dir') + 1] = str(work / 'incomplete-qa')
            partial = subprocess.run(command, cwd=work, capture_output=True, text=True)
            self.assertNotEqual(partial.returncode, 0)
            self.assertFalse((work / 'incomplete.pdf').exists())


if __name__ == '__main__':
    unittest.main(verbosity=2)
