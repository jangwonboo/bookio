---
name: bukio-pdf-capture
description: Capture user-accessible buk.io or NewPhilosopher ebooks as uniform PDFs, or compress those image PDFs into separate smaller files while preserving page dimensions and resolution. Use for ebook capture, PDF assembly, and compression of captured PDFs.
---

# buk.io ebook to PDF

Use the user's existing Chrome tab when available. Capture the rendered book through the supported browser tools, then assemble and validate the local images. Preserve the original book design and reading order.

For an existing captured PDF that only needs compression, skip browser capture and read [references/compression.md](references/compression.md). Compression is an optional operation requested by the user; do not apply it automatically to archival captures.

## Defaults and boundaries

- Default to the whole accessible book, at least 300 dpi output, uniform PDF page dimensions, and no viewer background above or below the book. Follow any explicit user overrides.
- Crop to the **book page boundary**. Do not remove whitespace belonging to the printed design unless the user explicitly requests internal margin trimming.
- Screenshot pixels and physical PDF dimensions jointly determine output dpi. Increasing pixel count does not recover detail missing from source images. Explain this distinction when relevant; never describe an enlarged low-resolution image as newly recovered detail.
- Use the access already available to the user. Do not bypass login, purchase, DRM, or capture restrictions; if blocked, report the concrete blocker. Do not reconstruct or decrypt hidden book resources.
- Keep source images, manifests, QA sheets, and build scripts in the current task's work directory. Deliver only requested outputs. Do not bundle book content into this skill.

## Browser capture

1. Initialize the available computer/browser tool according to its current documentation. Do not assume persistent JavaScript bindings exist. Read the screenshot and viewport capability documentation before using them. Select the requested Chrome tab and name the session if supported.
2. Inspect the live page count, current page, page image/frame bounds, navigation controls, side panels, and toolbars. Derive selectors from current DOM evidence; the observations in [references/capture.md](references/capture.md) are hints, not a substitute for inspecting the current viewer.
3. Explain that the larger virtual viewport may make the local monitor show only part of the book while the exported capture contains the complete page. Restore the viewport on completion or interruption when possible. Do not promise operation through sleep, browser suspension, or screen locking.
4. Use a viewport suitable for the requested raster size and book aspect ratio. A 3000 × 3600 CSS-pixel viewport at DPR 1 previously produced a 2644 × 3599 pixel page for a portrait book. **These are examples, not fixed dimensions for every book.** Use a wide enough viewport to place left/right navigation arrows outside the page.
5. Close side panels and hide viewer toolbars using the UI. Wait for layout and page-turn animations to settle by inspecting DOM state. A successful viewport call or click does not mean layout has finished.
6. Establish canonical output dimensions from fully loaded, stable pages. Prefer identical capture dimensions. If the viewer demonstrably uses slightly different page bounds, record the actual bounds per page and normalize with minimal white padding, without scaling or removing printed content; see the variable-bounds procedure in [references/capture.md](references/capture.md). All assembly inputs, including the cover and recaptures, must have identical dimensions. Choose the physical PDF size from these dimensions and the target dpi.
7. Capture only after all readiness conditions pass: expected page index, loaded image, expected image identity/content, stable bounds across consecutive observations, the documented geometry policy, complete containment within the viewport, and no overlapping controls. Checking only that the page is centered is insufficient.
8. Capture a short initial sample, inspect the cover and a text page, then process manageable batches. Save each successful capture and an up-to-date manifest immediately. Report progress approximately once per minute.
9. On timeout, inspect the actual visible page and last saved manifest entry before resuming. Do not blindly repeat a next-page click. Re-readiness-check every retry. After repeated failures at the same page, preserve progress and report the blocker rather than emitting an incomplete book as complete.
10. Restore the viewport and leave the user's source tab available. Do not erase unrelated browser state or change machine power settings.

Read [references/capture.md](references/capture.md) for the known viewer structure, readiness checks, and manifest format.

## Assembly and verification

Use the available PDF skill for PDF-specific requirements, and load the bundled workspace dependencies instead of hardcoding a machine-specific Python path. The helper needs Pillow, reportlab, pypdf, and pypdfium2.

Run the included assembler after completing the capture manifest:

```text
python scripts/assemble_pdf.py --manifest <work/captures/manifest.json> --output <outputs/book.pdf> --qa-dir <work/qa> --dpi 300
```

The helper rejects missing pages, duplicate indices, mismatched image dimensions, unexpectedly identical page images, and incomplete manifests before building. It preserves the supplied dimensions without resizing images. It verifies every PDF MediaBox and CropBox, embedded image dimensions, page count, and dpi on both axes, and renders contact sheets plus representative full-page previews.

Identical printed pages can be legitimate. Inspect any duplicate warning, then explicitly list the verified page indices with `--allow-duplicate-pages 2,179` if necessary. Do not suppress duplicate warnings by default.

Visually inspect all contact sheets for ordering, loading placeholders, blank captures, UI overlays, and clipped content; inspect representative text and cover previews at readable size. Pixel hashes alone cannot prove that a capture is correct. Correct affected captures and rebuild when necessary.

**The cover must have the same actual PDF page dimensions as the body.** A dpi check alone does not ensure this. Previously, a cover recaptured while a side-panel resize was still settling yielded 2520 × 3430 pixels while the body was 2644 × 3599. Both were tagged 300 dpi but had different physical sizes. The canonical-dimension capture gate and uniform-box output check prevent this failure.

If a previously saved PDF can no longer be parsed because a local document-protection system wrapped it, do not attempt to decrypt or bypass that system. If the original captured images remain readable and authorized, create a separately named corrected PDF from them and verify it immediately.

Deliver the PDF link, total pages, output dpi, and size. State the crop scope as viewer margins; disclose any actual limitations. Do not claim OCR/searchable text unless it was explicitly added and verified.

## Optional smaller copies

When the user requests compression, preserve the source and create a new file, normally `book_sm.pdf`. Read [references/compression.md](references/compression.md) for the JPEG Q85 workflow, batch command, collision handling, and verification. Keep pixel dimensions and physical page dimensions unchanged unless the user separately requests resizing. Use the supplied `requirements.txt` in the task's own virtual environment; do not install dependencies into the skill directory.

For transferring this skill to another session or machine, see [references/installation.md](references/installation.md). The package contains instructions and code, never captured books, login state, or task-specific absolute paths.
