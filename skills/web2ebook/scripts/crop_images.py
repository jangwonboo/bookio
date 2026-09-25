"""Save manually reviewed illustration boxes as lossless PNG screenshot crops."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re

from PIL import Image


def build(screens: Path, regions: Path, output: Path) -> list[dict]:
    if output.exists():
        raise FileExistsError(f"Choose a new output directory: {output}")
    data = json.loads(regions.read_text(encoding="utf-8"))
    specs = data.get("images")
    if not isinstance(specs, list) or not specs:
        raise ValueError('Region JSON must contain a nonempty "images" list')
    plans = []
    used = set()
    for item in specs:
        screen = int(item["screen"])
        name = str(item["name"])
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]*", name):
            raise ValueError(f"Use a simple lowercase image name: {name}")
        box = item["box"]
        if not (isinstance(box, list) and len(box) == 4 and all(isinstance(n, int) for n in box)):
            raise ValueError(f"Invalid crop box: {box}")
        sources = [p for p in screens.iterdir() if p.is_file() and p.stem.isdigit()
                   and int(p.stem) == screen and p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}]
        if len(sources) != 1:
            raise ValueError(f"Expected one screenshot for screen {screen}, found {len(sources)}")
        with Image.open(sources[0]) as image:
            width, height = image.size
        left, top, right, bottom = box
        if not (0 <= left < right <= width and 0 <= top < bottom <= height):
            raise ValueError(f"Crop outside screen {screen}: {box} / {width}x{height}")
        filename = f"{screen:03}-{name}.png"
        if filename in used:
            raise ValueError(f"Duplicate crop name: {filename}")
        used.add(filename)
        plans.append((sources[0], box, filename, item.get("alt", "")))
    output.mkdir(parents=True)
    records = []
    for source, box, filename, alt in plans:
        target = output / filename
        with Image.open(source) as image:
            crop = image.crop(tuple(box)).convert("RGB")
            crop.save(target, optimize=True)
            with Image.open(target) as check:
                if check.convert("RGB").tobytes() != crop.tobytes():
                    raise ValueError(f"Crop pixels changed: {filename}")
        records.append({"source": str(source.resolve()), "box": box, "file": filename,
                        "pixels": list(crop.size), "alt": alt,
                        "markdown": f"![{alt}](images/{filename})"})
    (output / "crops.json").write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    return records


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screens", required=True, type=Path)
    parser.add_argument("--regions", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    print(f"Saved {len(build(args.screens, args.regions, args.output_dir))} image crops")


if __name__ == "__main__":
    main()
