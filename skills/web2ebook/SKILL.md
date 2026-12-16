---
name: web2ebook
description: Capture user-accessible Kindle, Aladin, Bookio, or other web readers as text/Markdown/EPUB or screen-image PDF. Includes Bookio 300dpi/Q85 and Kindle current-window 200dpi margin workflows.
---

# Web reader to reading copy

Use one acquisition workflow for the requested reader and range, then choose the output route. The two output routes can share numbered screenshots and a source manifest, but a screen-image PDF does not contain extracted, searchable book text. Source-specific books, screenshots, credentials, and browser state stay in the task workspace, never in this skill package.

## Choose the output

| Requested result | Source and processing | Deliverable |
| --- | --- | --- |
| Searchable or reflowable book | Visible text and images when available; otherwise screenshot OCR with review | UTF-8 TXT, Markdown, HTML preview, EPUB; mandatory capture PDF when direct extraction is unavailable |
| Preserve the displayed page | Consecutive screenshots of the rendered reader | Image PDF at a stated physical DPI |
| Both | Capture once where practical, then run both output routes | Both sets of files |

Use the user's explicit format, range, DPI, layout, compression, and filename choices. If no format is stated and the distinction affects the result, ask whether they want the reflowable text/EPUB route, the page-image PDF route, or both before a whole-book run. Apply the saved PDF defaults below only for their respective site; Aladin and other readers use the generic image-PDF route at 300dpi unless the user chooses otherwise.

**Mandatory capture PDF:** When the requested book text or illustrations cannot be extracted directly and screenshots or OCR are needed, also create and retain a screen-image PDF covering the entire requested range, even for a TXT/Markdown/HTML/EPUB-only request. This also applies when only part of that range needs the fallback. Capture the range once and reuse those images for both outputs. Save the PDF as a final deliverable beside the reflowable files in `output/<book-name>/`, using the user's PDF settings or the site defaults below. Build and verify the PDF before deleting temporary source captures; keep it during cleanup. An OCR failure does not remove this PDF requirement. Report the PDF path and whether the text came from direct extraction, OCR, or a mixture. This standing requirement needs no additional confirmation; a later explicit user instruction can override it.

For Bookio, including NewPhilosopher and Skeptic, the saved PDF workflow captures all accessible requested issues, including reflowable issues at a stable readable viewport. Produce a 300dpi original and a separate JPEG Q85 `_sm.pdf` copy without overwriting the original. Use `newphilosopher_vol{xx}.pdf` or `skeptic_vol{xx}.pdf` when those series are requested. Measure the actual page bounds rather than assuming an old pixel size. Read [bookio-capture.md](references/bookio-capture.md) and, for compression, [compression.md](references/compression.md). The included `scripts/assemble_bookio_pdf.py` and `scripts/compress_pdf.py` implement this route.

For Kindle, the saved PDF workflow captures 10 consecutive reader screens from the current position, preserves the current window, zoom, DPR, font and layout, and excludes reader menus and progress controls from the saved image. Capture the unchanged browser view once per screen, then crop the renderer offline; do not request browser-side clipping or element screenshots. Reuse the same saved crop for PDF and OCR. Do not alternate capture modes or hide/show bars with CSS, printing, fullscreen or viewport changes; verify content and geometry with read-only checks before and after capture. Place the unchanged screenshot pixels on a centered 3:4 page with white margins at 200dpi; use a new `_scribe_margins.pdf` name. A whole-book request replaces the 10-screen default. Read [kindle-settings.json](kindle-settings.json) and [kindle-capture.md](references/kindle-capture.md); the included `scripts/capture_kindle.mjs`, `scripts/crop_viewport.py` and `scripts/build_kindle_pdf.py` implement this route. Do not apply Bookio's Q85 compression to Kindle by default.
Save full-book deliverables in `output/<book-name>/`; keep a book's original PDF and any `_sm` version together. Put samples and transient QA under task work unless the user explicitly wants them delivered. Do not create version-suffixed output folders merely to retry a test.

## Acquire from the live reader

Keep one approved browser connection across inspection, navigation and execution.
Do not create a new WebSocket for each tool call or poll a pending approval by
reconnecting. When necessary use `scripts/chrome_session.mjs` as a persistent
interactive bridge as described in [access-methods.md](references/access-methods.md).

Read [capture.md](references/capture.md) and [access-methods.md](references/access-methods.md). Inspect the actual user tab, title, accessible range, reading position, visible page bounds, and navigation. Prefer the supported browser connection when it remains stable: it can expose DOM text, image readiness, exact crop geometry, and viewport controls. If attaching to a reader closes or destabilizes it, stop claiming that reader and use the ordinary visible tab through desktop screenshot, input, and accessibility APIs. The two controls share the same capture contract but have different observability; do not claim they are functionally identical. Do not open a second reader session merely to force browser control.

Capture a short sample and inspect it before a batch. Keep consecutive numbered screenshots, source URL, initial position, capture bounds and pixel dimensions, hashes, reading order, and evidence for the requested end in a task-local manifest. A timeout, repeated screenshot, or progress percentage alone is not proof of the last page. Preserve the user's reader settings and restore the initial position when feasible. Do not fetch hidden ebook assets, bypass access controls, or decrypt content. Reader screens are not necessarily printed pages.

## Text, Markdown, and EPUB

Prefer visible semantic text and original displayed images. When the reader exposes only page images, use OCR; install [requirements.txt](requirements.txt) in a task-local Python environment and provide Tesseract with the relevant language. Save per-screen `.md` or `.txt` when available. Run:

```text
python <skill>/scripts/draft_ocr.py --screens <screens-dir> --output <new-draft-dir> [--text-dir <visible-text-dir>] [--language kor+eng]
```

Read [review.md](references/review.md). Reconcile screen boundaries, paragraphs, headings, quotations, emphasis, captions, footnotes, and figure placement against the rendered source. OCR confidence is not accuracy. A plain accessibility text range may omit inline formatting; use the screenshots to review it and report any styling that cannot be recovered. Save a corrected `reviewed.md`; a book-specific transcription or formatter stays in the task workspace. Use `scripts/crop_images.py` for reviewed illustration crops when useful.

```text
python <skill>/scripts/build_ebook.py --markdown <reviewed.md> --output-dir <new-output-dir> --title "Book title" --author "Author" [--cover <image-file>] [--basename book]
```

The builder refuses an existing output directory and creates TXT, Markdown, HTML preview, and EPUB 3. Verify text order, EPUB archive and links, headings, image placement, and actual reader rendering when available. State the review limits; screenshot font identity and a PDF DPI label do not determine reflowable EPUB typography.

## Screen-image PDF

Use the included Bookio or Kindle PDF builder when its saved layout is requested. Otherwise normalize the screenshots to one reviewed page size without stretching or trimming book content, write a complete manifest as described in [capture.md](references/capture.md), and run:

```text
python <skill>/scripts/build_image_pdf.py --manifest <captures/manifest.json> --output <new-output.pdf> --qa-dir <new-qa-dir> --dpi 300
```

The generic builder accepts a chosen positive DPI, refuses an existing PDF, checks contiguous image indices, dimensions and duplicate pixels, then verifies PDF page boxes and embedded raster dimensions and renders QA sheets. Review those sheets and representative full-size pages. DPI sets physical page size from the captured pixels; it does not add image detail. An image PDF is not searchable unless a separately reviewed OCR text layer is added and verified. Report the capture count, actual pixels, DPI, size, and any overlays or missing source content.
