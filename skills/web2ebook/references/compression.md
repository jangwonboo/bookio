# Compress captured PDFs

Use this workflow when compression is requested for an existing image PDF. No browser or login is needed. It operates on readable local PDFs; do not attempt to decrypt protected inputs. The helper supports this workflow's one-full-page-RGB-JPEG-per-page PDFs, not arbitrary mixed-content PDFs.

## Choose the operation

- Compression alone: retain every image's pixel dimensions and the PDF page dimensions. JPEG quality 85 with optimized encoding and 4:2:0 color sampling was a useful default in the tested magazine. Follow the user's quality setting.
- Resizing: reducing pixels also loses detail, even when the resized result is stored losslessly. Do this only when requested. The supplied compressor deliberately does not resize.
- DPI is pixels divided by physical inches. Changing a metadata number is not downsampling and does not create detail. Preserve both pixel dimensions and page boxes to retain effective DPI.
- PNG/Flate and JPEG 2000 lossless preserve the decoded source pixels but can be larger than an existing JPEG. Do not promise lossless size reduction or apply the one-page benchmark ratio to an entire collection.
- Separately compressing photographs while preserving text can help, but requires accurate page-region segmentation. It is not the default generic compressor.

The observed 35-volume collection retained 2650×3600 pixels and 636×864pt (300dpi), with JPEG Q85, `optimize=True`, `subsampling=2`. The original 11,951,943,493 bytes became 3,881,174,482 bytes across 6,028 pages. This is a past measured result, not a guarantee.

## Run

Resolve `<skill>` to this skill's actual installed directory. Create/use the task's virtual environment and install `<skill>/requirements.txt` there.

Single file:

```text
python <skill>/scripts/compress_pdf.py --input <work>/book.pdf --quality 85 --suffix _sm --jobs 1
```

Batch:

```text
python <skill>/scripts/compress_pdf.py --input-dir <work>/pdfs --pattern "newphilosopher_vol*.pdf" --quality 85 --suffix _sm --jobs 2
```

Use `--output-dir` to choose another destination and `--qa-root` to choose the QA directory. Otherwise output is alongside each input and QA is under `qa-compression/<output-stem>`. The default minimum effective DPI is 300; explicitly set `--min-dpi` if the user authorizes lower-resolution sources. Nothing is upscaled to meet that limit.

## Source protection and completion

- Input names already ending in the selected suffix are excluded, preventing accidental repeated lossy recompression.
- Existing output PDFs or QA directories cause a preflight failure. Do not delete or overwrite them to make a rerun succeed. For an interrupted batch, inspect completed output reports and choose only unfinished inputs, or choose a new destination/suffix as appropriate.
- The source is read only. SHA-256 is checked before and after processing. Temporary output is verified before exclusive creation of the final filename. If the final copy fails, only that call's incomplete newly created file is removed.
- Page count, image placement, MediaBox/CropBox, encoded image order/hashes, dimensions and effective DPI are checked. Shared image objects are recompressed once. Unsupported layouts, masks, rotations, non-JPEG sources and encrypted documents are rejected rather than silently flattened.
- QA contains all-page contact sheets, representative rendered pages and `compression.json`. Inspect the contact sheets and readable text/photo samples. A `verified` report means technical checks passed; `visual_review_required` remains true until the agent reviews the images and records that review in the task log.
- A nonzero batch exit means one or more files failed; retain successful results and report exact unfinished files. Do not describe a partial set as complete.
- Report original/compressed totals, reduction percentage, pages, preserved DPI, naming and location. This remains an image PDF unless OCR was separately requested and verified.

## Packaging and recordings

Store measured results and work notes without book images, PDF payloads, credentials, cookies, or browser storage files in the source repository. Keep task outputs local unless separately requested. Do not embed session-specific Windows paths in the reusable script.
