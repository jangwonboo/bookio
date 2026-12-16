"""Crop a Chrome viewport PNG offline; stdin image -> stdout JPEG, no resizing."""
import argparse
import io
import json
import math
import sys

from PIL import Image


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--geometry', required=True)
    args = parser.parse_args()
    geometry = json.loads(args.geometry)
    clip, scale = geometry['clip'], geometry['pixelScale']
    vw, vh = geometry['viewport']
    values = [scale, vw, vh, *(clip[key] for key in ('x', 'y', 'width', 'height'))]
    if not all(math.isfinite(value) for value in values) or min(scale, vw, vh, clip['width'], clip['height']) <= 0:
        raise ValueError('Invalid viewport geometry')
    if clip['x'] < 0 or clip['y'] < 0 or clip['x'] + clip['width'] > vw or clip['y'] + clip['height'] > vh:
        raise ValueError('Renderer must fit inside the unchanged viewport')
    nearest = lambda value: math.floor(value * scale + 0.5)
    left, top = nearest(clip['x']), nearest(clip['y'])
    width, height = nearest(clip['width']), nearest(clip['height'])
    if min(width, height) < 1:
        raise ValueError('Empty pixel crop')
    with Image.open(io.BytesIO(sys.stdin.buffer.read())) as image:
        if image.format != 'PNG':
            raise ValueError('Expected a lossless viewport PNG')
        if abs(image.width - vw * scale) > 1 or abs(image.height - vh * scale) > 1:
            raise ValueError('Viewport screenshot scale changed')
        if left + width > image.width or top + height > image.height:
            raise ValueError('Renderer extends beyond the screenshot')
        image.crop((left, top, left + width, top + height)).convert('RGB').save(
            sys.stdout.buffer, format='JPEG', quality=95, subsampling=0)


if __name__ == '__main__':
    main()
