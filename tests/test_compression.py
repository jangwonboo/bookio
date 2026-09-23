"""Observable compression invariants, using only synthetic images."""
import hashlib
import importlib.util
import io
import json
from pathlib import Path
import random
import sys
import tempfile
import unittest

from PIL import Image, ImageDraw
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT/'skills/bukio-pdf-capture/scripts'
sys.path.insert(0,str(SCRIPTS))
import compress_pdf as compression


class CompressionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix='bookio-compression-')
        self.root = Path(self.temp.name)
        self.source = self.root/'source.pdf'

    def tearDown(self):
        self.temp.cleanup()

    def make_pdf(self, repeated=False, page_size=(144,192), text_only=False):
        c = canvas.Canvas(str(self.source),pagesize=page_size)
        if text_only:
            c.drawString(10,10,'Vector PDF is not a capture')
            c.save()
            return
        rng = random.Random(42)
        im = Image.frombytes('RGB',(600,800),rng.randbytes(600*800*3))
        draw = ImageDraw.Draw(im)
        draw.rectangle((60,450,550,750),fill='white')
        draw.text((80,500),'Synthetic text / 300 dpi',fill='black')
        jpg = io.BytesIO()
        im.save(jpg,'JPEG',quality=97,subsampling=0)
        c.drawImage(ImageReader(io.BytesIO(jpg.getvalue())),0,0,width=page_size[0],height=page_size[1])
        c.showPage()
        if not repeated:
            im = im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            jpg = io.BytesIO()
            im.save(jpg,'JPEG',quality=97,subsampling=0)
        c.drawImage(ImageReader(io.BytesIO(jpg.getvalue())),0,0,width=page_size[0],height=page_size[1])
        c.showPage()
        c.save()

    def run_compress(self):
        return compression.compress_one(self.source,self.root/'source_sm.pdf',self.root/'qa')

    def test_pages_pixels_geometry_and_source_preserved(self):
        self.make_pdf()
        before = compression.digest(self.source)
        report = self.run_compress()
        self.assertEqual(compression.digest(self.source),before)
        self.assertEqual(report['pages'],2)
        self.assertEqual(report['min_dpi'],300)
        self.assertFalse(report['resized'])
        self.assertLess(report['compressed_bytes'],report['original_bytes'])
        self.assertTrue((self.root/'qa/sample_0001.png').is_file())
        output = PdfReader(self.root/'source_sm.pdf')
        for page in output.pages:
            image,info = compression.inspect_page(page,300)
            self.assertEqual(info['pixels'],[600,800])
            self.assertEqual(info['media_box'],[0,0,144,192])
            self.assertEqual(image['/Filter'],'/DCTDecode')
        evidence=json.loads((self.root/'qa/compression.json').read_text())
        self.assertEqual(len(evidence['encoded_page_sha256']),2)
        self.assertNotEqual(*evidence['encoded_page_sha256'])

    def test_shared_image_recompressed_only_once(self):
        self.make_pdf(repeated=True)
        self.run_compress()
        evidence=json.loads((self.root/'qa/compression.json').read_text())
        self.assertEqual(*evidence['encoded_page_sha256'])

    def test_existing_output_is_never_overwritten(self):
        self.make_pdf()
        target=self.root/'source_sm.pdf'
        target.write_bytes(b'preserve me')
        with self.assertRaisesRegex(ValueError,'already exists'):
            self.run_compress()
        self.assertEqual(target.read_bytes(),b'preserve me')
        self.assertFalse((self.root/'qa').exists())

    def test_low_resolution_and_vector_input_rejected(self):
        self.make_pdf(page_size=(288,384))
        with self.assertRaisesRegex(ValueError,'below requested minimum'):
            self.run_compress()
        self.assertFalse((self.root/'source_sm.pdf').exists())
        self.make_pdf(text_only=True)
        with self.assertRaises(ValueError):
            self.run_compress()
        self.assertFalse((self.root/'source_sm.pdf').exists())

    def test_batch_collision_detected_before_any_output(self):
        self.make_pdf()
        another=self.root/'another.pdf'
        another.write_bytes(self.source.read_bytes())
        (self.root/'source_sm.pdf').write_bytes(b'existing')
        with self.assertRaisesRegex(ValueError,'already exists'):
            compression.plan_inputs([self.source,another])
        self.assertFalse((self.root/'another_sm.pdf').exists())

    def test_suffix_outputs_excluded_and_final_creation_exclusive(self):
        self.make_pdf()
        jobs=compression.plan_inputs([self.source,self.root/'unrelated_sm.pdf'])
        self.assertEqual(len(jobs),1)
        target=self.root/'final.pdf'
        target.write_bytes(b'existing')
        with self.assertRaises(FileExistsError):
            compression.publish_new(self.source,target)
        self.assertEqual(target.read_bytes(),b'existing')

    def test_shared_qa_directory_collision_rejected(self):
        self.make_pdf()
        second=self.root/'second/source.pdf'
        second.parent.mkdir()
        second.write_bytes(self.source.read_bytes())
        with self.assertRaisesRegex(ValueError,'same QA directory'):
            compression.plan_inputs([self.source,second],qa_root=self.root/'shared-qa')


if __name__=='__main__':
    unittest.main(verbosity=2)
