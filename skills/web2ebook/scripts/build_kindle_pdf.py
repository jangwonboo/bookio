"""Build a centered 3:4 Kindle capture PDF without resizing/recompressing JPEGs."""
import argparse
import hashlib
import json
import math
from pathlib import Path

from PIL import Image
from pypdf import PdfReader
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader

from kindle_assemble_pdf import load_captures, render_qa, require


def main():
    defaults = json.loads((Path(__file__).resolve().parents[1] / 'kindle-settings.json').read_text(encoding='utf-8'))['pdf']
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--qa-dir', type=Path, required=True)
    parser.add_argument('--dpi', type=float, default=defaults['dpi'])
    parser.add_argument('--margin-pixels', type=float, default=defaults['minimum_margin_pixels'])
    args = parser.parse_args()
    require(math.isfinite(args.dpi) and args.dpi > 0, 'Invalid dpi')
    require(math.isfinite(args.margin_pixels) and args.margin_pixels > 0, 'Margins must be positive')
    require(not args.output.exists(), 'Output already exists; choose a new filename')
    require(not args.qa_dir.exists(), 'QA directory already exists; choose a new directory')
    data, paths, duplicates = load_captures(args.manifest.resolve(), set())
    require(data.get('status') != 'capturing', 'Capture has not been finalized')
    w, h = data['capture_width'], data['capture_height']
    rw, rh = defaults['page_ratio']
    unit = math.ceil(max((w + 2 * args.margin_pixels) / rw,
                         (h + 2 * args.margin_pixels) / rh))
    cw, ch = rw * unit, rh * unit
    scale = 72 / args.dpi
    pw, ph = cw * scale, ch * scale
    iw, ih = w * scale, h * scale
    dx, dy = (pw - iw) / 2, (ph - ih) / 2
    hashes = []
    for path in paths:
        with Image.open(path) as im:
            require(im.format == 'JPEG', 'Expected original JPEG screenshot')
        hashes.append(hashlib.sha256(path.read_bytes()).hexdigest())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive final creation protects existing documents even under concurrent runs.
    with args.output.open('xb') as output:
        pdf = canvas.Canvas(output, pagesize=(pw, ph), pageCompression=1)
        pdf.setTitle(data.get('title', 'Kindle capture'))
        pdf.setSubject(f'Original screenshots, {args.dpi:g}dpi, centered 3:4 margins')
        for path in paths:
            pdf.drawImage(ImageReader(str(path)), dx, dy, width=iw, height=ih)
            pdf.showPage()
        pdf.save()
    reader = PdfReader(args.output)
    require(len(reader.pages) == len(paths), 'Wrong page count')
    for index, page in enumerate(reader.pages):
        require(tuple(page.mediabox) == tuple(page.cropbox), 'CropBox mismatch')
        require(abs(float(page.mediabox.width) - pw) < 1e-4
                and abs(float(page.mediabox.height) - ph) < 1e-4, 'Page size mismatch')
        objects = [obj.get_object() for obj in page['/Resources']['/XObject'].values()]
        require(len(objects) == 1 and objects[0].get('/Subtype') == '/Image', 'Expected one image')
        im = objects[0]
        require((im['/Width'], im['/Height']) == (w, h), 'Raster dimensions changed')
        require(hashlib.sha256(im.get_data()).hexdigest() == hashes[index], 'JPEG bytes changed')
        transforms = [list(map(float, values)) for values, op in page.get_contents().operations if op == b'cm']
        require(any(all(abs(a - b) < 1e-4 for a, b in zip(t, [iw, 0, 0, ih, dx, dy]))
                    for t in transforms), 'Image placement mismatch')
        require(hashlib.sha256(paths[index].read_bytes()).hexdigest() == hashes[index], 'Source changed')
    render_qa(args.output, args.qa_dir, len(paths))
    report = {'pages': len(paths), 'capture_pixels': [w, h], 'canvas_equivalent_pixels': [cw, ch],
              'dpi': args.dpi, 'page_points': [pw, ph], 'ratio': [rw, rh],
              'margins_mm': {'left_right': dx * 25.4 / 72, 'top_bottom': dy * 25.4 / 72},
              'jpeg_streams_unchanged': True, 'bytes': args.output.stat().st_size,
              'visual_review_required': True}
    (args.qa_dir / 'verification.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report))


if __name__ == '__main__':
    main()
