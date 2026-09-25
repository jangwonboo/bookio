"""End-to-end tests using two synthetic images; no site or book content."""
import argparse
import hashlib
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from PIL import Image, ImageDraw

parser = argparse.ArgumentParser()
parser.add_argument('--work-dir', type=Path, default=Path('work/smoke-test'))
args = parser.parse_args()
package = Path(__file__).resolve().parent.parent
run = args.work_dir.resolve() / datetime.now().strftime('run-%Y%m%d-%H%M%S-%f')
raw = run / 'raw'
raw.mkdir(parents=True)


def command(script, *arguments, fails=False):
    result = subprocess.run(
        [sys.executable, str(package/'scripts'/script), *map(str, arguments)],
        text=True, capture_output=True, check=False,
    )
    if fails:
        assert result.returncode != 0, 'Expected rejection, but command succeeded'
    else:
        assert result.returncode == 0, result.stdout + result.stderr
    return result


entries = []
for index, background in ((1, 'white'), (2, '#245a80')):
    image = Image.new('RGB', (2644, 3599), background)
    draw = ImageDraw.Draw(image)
    draw.rectangle((140, 140, 2500, 3450), outline='#ed8230', width=20)
    draw.text((180, 180), f'SYNTHETIC TEST PAGE {index}', fill='#ed8230')
    draw.line((180, 250, 2400, 3300), fill='#ed8230', width=20)
    file = raw/f'{index:03}.jpg'
    image.save(file, quality=95)
    entries.append({'index': index, 'file': f'raw/{file.name}',
                    'sha256': hashlib.sha256(file.read_bytes()).hexdigest()})

manifest = {'source_url': 'https://example.invalid/synthetic', 'title': 'Synthetic smoke test',
            'expected_pages': 2, 'capture_width': 2644, 'capture_height': 3599, 'pages': entries}
(run/'raw-manifest.json').write_text(json.dumps(manifest), encoding='utf-8')
command('prepare_rounded_captures.py', run, '--require-complete')
command('assemble_pdf.py', '--manifest', run/'manifest.json', '--output', run/'synthetic.pdf',
        '--qa-dir', run/'qa', '--dpi', 300)
verification = json.loads((run/'qa/verification.json').read_text(encoding='utf-8'))
assert verification['pages'] == 2
assert verification['pixel_dimensions'] == [2650, 3600]
assert verification['page_points'] == [636, 864]
assert verification['min_dpi'] == 300
assert verification['uniform_page_boxes']

# Kindle can explicitly request 200 dpi without changing the raster pixels.
command('assemble_pdf.py', '--manifest', run/'manifest.json', '--output', run/'synthetic-200dpi.pdf',
        '--qa-dir', run/'qa-200dpi', '--dpi', 200)
lower_dpi = json.loads((run/'qa-200dpi/verification.json').read_text(encoding='utf-8'))
assert lower_dpi['pixel_dimensions'] == [2650, 3600]
assert lower_dpi['page_points'] == [954, 1296]
assert lower_dpi['min_dpi'] == 200
for invalid_dpi in ('0', '-1', 'nan', 'inf'):
    invalid = command('assemble_pdf.py', '--manifest', run/'manifest.json',
                      '--output', run/'invalid.pdf', '--qa-dir', run/'invalid-qa',
                      '--dpi', invalid_dpi, fails=True)
    assert 'dpi must be finite and positive' in invalid.stderr

# Existing outputs must be protected.
existing = command('assemble_pdf.py', '--manifest', run/'manifest.json', '--output', run/'synthetic.pdf',
                   '--qa-dir', run/'qa', fails=True)
assert 'Output already exists' in existing.stderr

# Incomplete capture sets must not become a finished book.
missing = run/'missing'
missing.mkdir()
(missing/'raw-manifest.json').write_text(json.dumps({**manifest, 'pages': entries[:1]}), encoding='utf-8')
rejected = command('prepare_rounded_captures.py', missing, '--require-complete', fails=True)
assert 'Capture incomplete' in rejected.stderr

# Identical images require explicit review; they are not silently accepted.
padded = json.loads((run/'manifest.json').read_text(encoding='utf-8'))
padded['pages'][1]['file'] = padded['pages'][0]['file']
(run/'duplicate-manifest.json').write_text(json.dumps(padded), encoding='utf-8')
duplicates = command('assemble_pdf.py', '--manifest', run/'duplicate-manifest.json',
                     '--output', run/'duplicate.pdf', '--qa-dir', run/'duplicate-qa', fails=True)
assert 'Identical page images need visual review' in duplicates.stderr
print(json.dumps({'status': 'PASS', 'pages': 2, 'pixels': [2650, 3600], 'dpi': [300, 200],
                  'guards': ['invalid_dpi', 'existing_output', 'missing_pages', 'duplicate_images'],
                  'test_directory': str(run)}))
