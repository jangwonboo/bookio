# Kindle reader capture — 2026-09-25

## Foundations of Computer Vision (`B0C5V9KF13`)

- Opened the user's existing Chrome profile through its approved DevTools connection. The separate automation profile was not used.
- Captured the whole displayed book from the cover through **Page 1529 of 1529 (100%)**. The final ArrowRight action produced no new page. One reader stall at Page 1474 was resolved by reloading the same tab; subsequent captures were checked for gaps and duplicates.
- Final local artifact: [`foundations_of_computer_vision_300dpi.pdf`](../web2ebook/output/foundations_of_computer_vision/foundations_of_computer_vision_300dpi.pdf). It has **1,340 pages**, is **482,360,703 bytes**, and has SHA-256 `7A1C7B0E8B65EF8CCA2BC86BBAEE9A01E186B82DEC359355773D42C38A58692B`.
- The Chrome crop was `#kr-renderer` at CSS `(101, 60, 814, 1089)` with DPR 1.25. Every captured image was **1018 × 1361 pixels**; the PDF centers it on a **1107 × 1476 pixel equivalent 3:4 canvas at 300 dpi**, without resizing the image. The top menu and bottom progress controls are outside the crop.
- Verification found 1,340 distinct screenshots, uniform dimensions, the correct PDF page count and page boxes, and unchanged JPEG streams in the PDF. Cover, middle text/figure page, and final page were visually reviewed.
- The visible Kindle renderer exposed a single full-page image and **zero book text characters on all 1,340 screens**. This PDF is therefore image-based. The skill's direct text/image path requires visible semantic text; it could not produce source-text Markdown for this title. The user selected **PDF only**. OCR, Markdown, and separate image deliverables were not produced.
- The PDF stays local because `output/` and `*.pdf` are intentionally Git-ignored. Task-specific temporary captures, samples, partial PDFs, QA images, and connection probes were removed from `work/` after verification.

## Through Two Doors at Once (`B079KTT95K`)

- In the existing Chrome tab, checked the cover, front matter, and a body page with both prose and an illustration (displayed Page 11 of 291).
- The sampled body page was also one full-page image with **zero visible book text nodes**. Direct text/figure extraction was unavailable in this checked range; the entire book was not inspected.
- Restored the reader to **Location 1 of 4562 (0%)** after the probe. No output was requested or created for this title.

The current `web2ebook` skill supports direct extraction only when the live reader exposes visible semantic text. Its Kindle capture helper saves screenshots; its OCR helper is the fallback for image-only pages. The earlier *Switch* Markdown in this workspace was assembled from OCR, not from directly copied Kindle text.
