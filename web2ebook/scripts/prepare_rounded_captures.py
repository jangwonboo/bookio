"""Pad verified browser screenshots to the requested raster size without resizing."""
import argparse
import hashlib
import json
from pathlib import Path
from PIL import Image

parser = argparse.ArgumentParser()
parser.add_argument('directory', type=Path)
parser.add_argument('--require-complete', action='store_true')
args = parser.parse_args()
directory = args.directory.resolve()
data = json.loads((directory/'raw-manifest.json').read_text(encoding='utf-8'))
entries = sorted(data['pages'], key=lambda p:p['index'])
if args.require_complete:
    assert [p['index'] for p in entries] == list(range(1, data['expected_pages']+1)), 'Capture incomplete'
target = (2650, 3600)
raw_size = (data['capture_width'], data['capture_height'])
assert all(0 <= target[i]-raw_size[i] <= 12 for i in (0,1)), 'Excess padding: verify viewport and crop'
padded_dir = directory/'padded'
padded_dir.mkdir(exist_ok=True)
processed = []
for entry in entries:
    src = directory/entry['file']
    assert hashlib.sha256(src.read_bytes()).hexdigest() == entry['sha256'], f'Changed capture {src}'
    dest = padded_dir/f'{entry["index"]:03}.jpg'
    with Image.open(src) as image:
        image.load()
        assert image.size == raw_size, f'Mismatched capture dimensions {src}'
        canvas = Image.new('RGB', target, 'white')
        offset = ((target[0]-image.width)//2, (target[1]-image.height)//2)
        canvas.paste(image.convert('RGB'), offset)
        canvas.save(dest, format='JPEG', quality=97, subsampling=0, dpi=(300,300))
    with Image.open(dest) as check:
        assert check.size == target
    processed.append({'index':entry['index'], 'file':str(dest.relative_to(directory)), 'source_file':entry['file']})
manifest = {**data, 'capture_width':target[0], 'capture_height':target[1], 'pages':processed,
            'normalization':{'method':'white_padding_no_resize', 'source_pixels':raw_size,
                             'output_pixels':target, 'offset_xy':offset, 'jpeg_quality':97, 'jpeg_subsampling':0}}
(directory/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps({'prepared':len(processed),'expected':data['expected_pages'],'pixels':target,'offset_xy':offset}))
