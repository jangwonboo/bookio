"""Create a per-screen OCR/DOM draft from numbered web-reader screenshots."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

from PIL import Image


IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}


def numbered_screens(directory: Path, start: int | None, end: int | None) -> list[tuple[int, Path]]:
    found: dict[int, Path] = {}
    for path in directory.iterdir():
        if path.is_file() and path.suffix.lower() in IMAGE_EXTS and path.stem.isdigit():
            number = int(path.stem)
            if number in found:
                raise ValueError(f"Multiple images for screen {number}")
            found[number] = path
    selected = [(i, path) for i, path in sorted(found.items())
                if (start is None or i >= start) and (end is None or i <= end)]
    if not selected:
        raise ValueError("No numbered screen images in the requested range")
    numbers = [i for i, _ in selected]
    if numbers != list(range(numbers[0], numbers[-1] + 1)):
        raise ValueError("Screen indices must be contiguous")
    if start is not None and numbers[0] != start:
        raise ValueError("Requested start screen is missing")
    if end is not None and numbers[-1] != end:
        raise ValueError("Requested end screen is missing")
    return selected


def ocr_draft(raw: str) -> str:
    paragraphs = []
    for block in re.split(r"\n\s*\n", raw.strip()):
        if not block.strip():
            continue
        # Keep a visible hyphen at a line edge. Its meaning needs source review.
        block = re.sub(r"-\s*\n\s*", "-", block)
        block = re.sub(r"\s*\n\s*", " ", block)
        paragraphs.append(re.sub(r"\s+", " ", block).strip())
    return "\n\n".join(paragraphs)


def word_stats(path: Path) -> dict:
    with path.open(encoding="utf-8", newline="") as stream:
        rows = [r for r in csv.DictReader(stream, delimiter="\t")
                if r["level"] == "5" and r["text"].strip()]
    confidences = [float(r["conf"]) for r in rows if float(r["conf"]) >= 0]
    return {"words": len(rows),
            "mean_word_confidence_not_accuracy": round(sum(confidences) / len(confidences), 2) if confidences else None,
            "low_confidence_words": [{"text": r["text"], "confidence": float(r["conf"])}
                                     for r in rows if 0 <= float(r["conf"]) < 75]}


def build(screens: Path, output: Path, text_dir: Path | None, tesseract: str | None,
          language: str, dpi: int, psm: int, start: int | None, end: int | None) -> dict:
    if output.exists():
        raise FileExistsError(f"Choose a new output directory: {output}")
    if not screens.is_dir():
        raise NotADirectoryError(screens)
    if text_dir is not None and not text_dir.is_dir():
        raise NotADirectoryError(text_dir)
    selected = numbered_screens(screens, start, end)
    for number, path in selected:
        with Image.open(path) as image:
            image.verify()
    output.mkdir(parents=True)
    (output / "pages").mkdir()
    (output / "ocr").mkdir()
    combined, records = [], []
    for number, source in selected:
        with Image.open(source) as image:
            dimensions = list(image.size)
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        stem = f"{number:03}"
        rich = text_dir / f"{stem}.md" if text_dir else None
        plain = text_dir / f"{stem}.txt" if text_dir else None
        record = {"screen": number, "source_image": str(source.resolve()),
                  "sha256": digest, "pixels": dimensions}
        if rich is not None and rich.is_file():
            draft = rich.read_text(encoding="utf-8").strip()
            record.update({"text_source": "visible-dom-reviewed-markdown", "text_file": str(rich.resolve())})
        elif plain is not None and plain.is_file():
            draft = plain.read_text(encoding="utf-8").strip()
            record.update({"text_source": "visible-dom-plain-text", "text_file": str(plain.resolve())})
        else:
            executable = tesseract or shutil.which("tesseract")
            if not executable:
                raise FileNotFoundError("Tesseract is required for screens without DOM text")
            base = output / "ocr" / stem
            command = [str(executable), str(source), str(base), "-l", language,
                       "--dpi", str(dpi), "--psm", str(psm), "txt", "tsv"]
            result = subprocess.run(command, env={**os.environ, "OMP_THREAD_LIMIT": "1"},
                                    capture_output=True, text=True, encoding="utf-8")
            if result.returncode:
                raise RuntimeError(f"OCR failed on screen {number}: {result.stderr.strip()}")
            draft = ocr_draft(base.with_suffix(".txt").read_text(encoding="utf-8"))
            record.update({"text_source": "ocr", "ocr": f"ocr/{stem}.txt",
                           "ocr_stats": word_stats(base.with_suffix(".tsv"))})
        (output / "pages" / f"{stem}.md").write_text(draft + "\n", encoding="utf-8")
        combined.append(f"<!-- reader screen {stem} -->\n\n{draft}")
        records.append(record)
    (output / "draft.md").write_text("\n\n".join(combined) + "\n", encoding="utf-8")
    report = {"screens": len(records), "first_screen": records[0]["screen"],
              "last_screen": records[-1]["screen"], "pages": records,
              "note": "Draft only: screen boundaries, paragraphs, OCR errors and typography require source review."}
    (output / "extraction.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screens", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--text-dir", type=Path)
    parser.add_argument("--tesseract", help="Path to Tesseract; defaults to PATH")
    parser.add_argument("--language", default="eng")
    parser.add_argument("--dpi", type=int, default=200)
    parser.add_argument("--psm", type=int, default=3)
    parser.add_argument("--start", type=int)
    parser.add_argument("--end", type=int)
    args = parser.parse_args()
    if args.dpi <= 0 or not 0 <= args.psm <= 13:
        parser.error("DPI must be positive and PSM must be 0–13")
    report = build(args.screens, args.output, args.text_dir, args.tesseract,
                   args.language, args.dpi, args.psm, args.start, args.end)
    print(json.dumps({k: report[k] for k in ("screens", "first_screen", "last_screen")}))


if __name__ == "__main__":
    main()
