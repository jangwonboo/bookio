"""Verify the distributable in an extracted folder, without repository imports."""
import hashlib
import io
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

from PIL import Image, ImageDraw
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from pypdf import PdfReader

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from package_skill import WEB2EBOOK_FILES, VERSIONS


class PackageTests(unittest.TestCase):
    def test_archive_and_isolated_execution(self):
        archive=ROOT/'dist'/f'web2ebook-{VERSIONS["web2ebook"]}.skill'
        self.assertEqual(archive.read_bytes(),archive.with_suffix('.zip').read_bytes())
        expected={f'web2ebook/{p}' for p in WEB2EBOOK_FILES}
        with tempfile.TemporaryDirectory(prefix='bookio-skill-install-') as name:
            temporary=Path(name)
            with zipfile.ZipFile(archive) as z:
                self.assertEqual(set(z.namelist()),expected)
                self.assertIsNone(z.testzip())
                for member in z.namelist():
                    self.assertEqual(z.read(member),(ROOT/'skills'/member).read_bytes())
                z.extractall(temporary)
            helper=temporary/'web2ebook/scripts/compress_pdf.py'
            source=temporary/'sample.pdf'
            im=Image.new('RGB',(600,800),'#f0efe6')
            draw=ImageDraw.Draw(im)
            draw.rectangle((60,80,550,400),fill='#245a80')
            draw.text((60,500),'Synthetic book page / 300 dpi',fill='black')
            blob=io.BytesIO()
            im.save(blob,'JPEG',quality=97,subsampling=0)
            c=canvas.Canvas(str(source),pagesize=(144,192))
            c.drawImage(ImageReader(io.BytesIO(blob.getvalue())),0,0,width=144,height=192)
            c.save()
            original_hash=hashlib.sha256(source.read_bytes()).hexdigest()
            result=subprocess.run([sys.executable,str(helper),'--input',str(source),'--jobs','1'],
                                  cwd=temporary,capture_output=True,text=True,encoding='utf-8')
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            self.assertEqual(hashlib.sha256(source.read_bytes()).hexdigest(),original_hash)
            self.assertEqual(len(PdfReader(temporary/'sample_sm.pdf').pages),1)
            self.assertTrue((temporary/'qa-compression/sample_sm/compression.json').is_file())
            self.assertTrue((temporary/'qa-compression/sample_sm/sample_0001.png').is_file())


if __name__=='__main__':
    unittest.main(verbosity=2)
