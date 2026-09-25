"""Build and verify a page-image PDF from visible reader captures."""
import argparse
import hashlib
import json
import math
from collections import defaultdict
from pathlib import Path

from PIL import Image, ImageDraw
from pypdf import PdfReader
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
import pypdfium2 as pdfium


def require(condition, message):
    if not condition:
        raise ValueError(message)


def load_captures(manifest_path, allowed_duplicates):
    data = json.loads(manifest_path.read_text(encoding='utf-8-sig'))
    require(data.get('complete', True) is not False,
            'Capture manifest is incomplete; verify the requested range before building')
    count = data['expected_pages']
    width, height = data['capture_width'], data['capture_height']
    require(type(count) is int and count > 0, 'expected_pages must be a positive integer')
    require(all(type(n) is int and n > 0 for n in (width, height)), 'Invalid capture dimensions')
    entries = data['pages']
    require(all(type(e.get('index')) is int for e in entries), 'Invalid page index')
    require(sorted(e['index'] for e in entries) == list(range(1, count + 1)),
            'Manifest must contain exactly one entry for each page, with no gaps or duplicate indices')
    require(allowed_duplicates <= set(range(1, count + 1)), 'Duplicate override contains an invalid index')
    paths, hashes = [], defaultdict(list)
    for entry in sorted(entries, key=lambda e: e['index']):
        path = Path(entry.get('file') or entry.get('filename', ''))
        if not path.is_absolute():
            path = manifest_path.parent / path
        require(path.is_file(), f'Missing capture: page {entry["index"]}: {path}')
        with Image.open(path) as im:
            im.load()
            require(im.size == (width, height),
                    f'Page {entry["index"]}: image size {im.size}, expected {(width, height)}; recapture this page')
            digest = hashlib.sha256(im.convert('RGB').tobytes()).hexdigest()
        hashes[digest].append(entry['index'])
        paths.append(path.resolve())
    duplicates = [indices for indices in hashes.values() if len(indices) > 1]
    unexpected = [indices for indices in duplicates if not set(indices) <= allowed_duplicates]
    require(not unexpected, f'Identical page images need visual review: {unexpected}')
    return data, paths, duplicates


def verify_pdf(path, count, width, height, dpi):
    expected = (width * 72 / dpi, height * 72 / dpi)
    reader = PdfReader(path)
    require(len(reader.pages) == count, 'PDF page count mismatch')
    boxes, min_dpi = set(), float('inf')
    for index, page in enumerate(reader.pages, 1):
        media = tuple(float(v) for v in page.mediabox)
        crop = tuple(float(v) for v in page.cropbox)
        boxes.add(media)
        require(media == crop, f'Page {index}: MediaBox/CropBox mismatch')
        require(abs(media[0]) < 1e-6 and abs(media[1]) < 1e-6, f'Page {index}: nonzero page origin')
        pw, ph = float(page.mediabox.width), float(page.mediabox.height)
        require(abs(pw - expected[0]) < 1e-4 and abs(ph - expected[1]) < 1e-4,
                f'Page {index}: wrong physical page size')
        resources = page['/Resources'].get_object()
        objects = resources['/XObject'].get_object()
        images = [obj.get_object() for obj in objects.values()
                  if obj.get_object().get('/Subtype') == '/Image']
        require(len(images) == 1, f'Page {index}: expected one embedded capture')
        im = images[0]
        require((int(im['/Width']), int(im['/Height'])) == (width, height),
                f'Page {index}: embedded raster dimensions changed')
        xdpi, ydpi = width * 72 / pw, height * 72 / ph
        require(xdpi >= dpi - 1e-3 and ydpi >= dpi - 1e-3, f'Page {index}: insufficient dpi')
        min_dpi = min(min_dpi, xdpi, ydpi)
    require(len(boxes) == 1, 'PDF page sizes are not uniform')
    return {'pages': count, 'pixel_dimensions': [width, height],
            'page_points': list(expected), 'page_mm': [v * 25.4 / 72 for v in expected],
            'uniform_page_boxes': True, 'min_dpi': round(min_dpi, 5)}


def render_qa(pdf_path, directory, count):
    directory.mkdir(parents=True, exist_ok=True)
    doc = pdfium.PdfDocument(str(pdf_path))
    try:
        for start in range(0, count, 30):
            amount = min(30, count - start)
            sheet = Image.new('RGB', (1500, math.ceil(amount / 6) * 360), '#dddddd')
            draw = ImageDraw.Draw(sheet)
            for offset in range(amount):
                index = start + offset
                page = doc[index]
                scale = min(240 / page.get_width(), 327 / page.get_height())
                bitmap = page.render(scale=scale)
                try:
                    image = bitmap.to_pil().convert('RGB')
                    image.thumbnail((240, 327))
                    x, y = (offset % 6) * 250, (offset // 6) * 360
                    sheet.paste(image, (x, y + 22))
                    draw.text((x + 5, y + 5), str(index + 1), fill='black')
                finally:
                    bitmap.close()
                    page.close()
            sheet.save(directory / f'pages_{start+1:04}_{start+amount:04}.jpg', quality=92)
        for index in sorted({0, min(1, count - 1), min(5, count - 1), count // 2, count - 1}):
            page = doc[index]
            bitmap = page.render(scale=min(1200 / page.get_width(), 1600 / page.get_height()))
            try:
                bitmap.to_pil().save(directory / f'sample_{index+1:04}.png')
            finally:
                bitmap.close()
                page.close()
    finally:
        doc.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--qa-dir', type=Path, required=True)
    parser.add_argument('--dpi', type=float, default=300)
    parser.add_argument('--allow-duplicate-pages', default='', help='Comma-separated visually reviewed indices')
    args = parser.parse_args()
    require(math.isfinite(args.dpi) and args.dpi > 0, 'dpi must be finite and positive')
    require(not args.output.exists(), 'Output already exists; choose a new filename to preserve the previous PDF')
    allowed = {int(v.strip()) for v in args.allow_duplicate_pages.split(',') if v.strip()}
    data, paths, duplicates = load_captures(args.manifest.resolve(), allowed)
    width, height, count = data['capture_width'], data['capture_height'], data['expected_pages']
    args.output.parent.mkdir(parents=True, exist_ok=True)
    page_size = (width * 72 / args.dpi, height * 72 / args.dpi)
    pdf = canvas.Canvas(str(args.output), pagesize=page_size, pageCompression=1)
    pdf.setTitle(data.get('title', 'Web reader capture'))
    pdf.setSubject(f'Visible reader capture; uniform page size; {args.dpi:g} dpi output')
    for index, path in enumerate(paths, 1):
        pdf.drawImage(ImageReader(str(path)), 0, 0, width=page_size[0], height=page_size[1])
        pdf.showPage()
        if index % 30 == 0 or index == count:
            print(f'Added {index}/{count}', flush=True)
    pdf.save()
    report = verify_pdf(args.output, count, width, height, args.dpi)
    render_qa(args.output, args.qa_dir, count)
    report.update({'bytes': args.output.stat().st_size, 'reviewed_duplicate_groups': duplicates,
                   'visual_review_required': True})
    (args.qa_dir / 'verification.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps(report), flush=True)


if __name__ == '__main__':
    main()
