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

## Capture PDF retention rule (web2ebook 2.0.1)

- At the user's request, future screenshot/OCR fallbacks must also deliver a capture PDF of the entire requested range, including when only Markdown or EPUB was requested or only some pages need the fallback.
- Keep this verified PDF in `output/<book-name>/` alongside the requested reflowable files. Verify it before deleting source captures and preserve it during cleanup, even if OCR fails.
- Existing site-specific DPI and margin defaults remain unchanged. The installed skill and distributable include this rule; final reports must distinguish direct extraction, OCR, and mixed text sources.

## Kindle display flicker fix (web2ebook 2.0.2)

- Tested B079KTT95K in the existing ordinary Chrome session. The old helper captured each screen twice to compare hashes. Replaced this with one capture and read-only readiness/content/geometry checks before and after it; reject overlapping reader controls and preserve the page on retry.
- The first diagnostic compared full-view and clipped cover captures. A subsequent five-screen body test used CDP surface clipping. DOM sampling reported unchanged geometry, but the user still observed some transient display changes. DOM measurements alone therefore did not validate visible stability.
- The final adapter captures the unchanged Chrome view as PNG with `fromSurface: false`, `captureBeyondViewport: false`, and no browser-side clip. `crop_viewport.py` crops those bytes offline and produces a Q95 JPEG without resizing. The browser never receives crop dimensions or CSS/device-metric changes.
- Retested displayed pages 6, 7 and 8, including a prose/illustration page. Three screen captures produced three images; viewport 1014 x 1263 CSS, DPR 1.25, crop (101, 60, 812, 1113), output 1015 x 1391 pixels. The user reported the layout appeared stable. This comparison points to the former capture path, without isolating clipping from the surface flag as the sole cause.
- The test PDF had 3 pages, 200dpi, centered 3:4 margins and 1,537,355 bytes. PDF verification confirmed original JPEG streams and page geometry; visual review confirmed no title/menu/progress bars in the crops. The sample and diagnostic captures were removed after the full-book PDF below passed verification.
- Returned the reader to Location 1 of 4562 (0%), verified the original viewport/DPR/renderer bounds, and detached the single connection. Browser settings were not changed.

## Through Two Doors at Once: full-book completion

- Captured from the cover at Location 1 (0%) through the index, author biography and two final publisher pages. The reader showed Page 291 of 291 (100%) before the final publisher pages; these were included. After the final Penguin Random House page, one further ArrowRight left content and position unchanged for 30 seconds. The final viewport was visually checked before marking the manifest complete.
- Final local file: [`through_two_doors_at_once_scribe_margins.pdf`](../web2ebook/output/through_two_doors_at_once/through_two_doors_at_once_scribe_margins.pdf), **249 reader screens, 200dpi, 150,020,405 bytes**. Reader-screen count differs from printed page numbering. SHA-256: `9de42945333200387463d28727271e772304cbed943a185cd20283ae2810c2d3`.
- Each page turn waited for changed content, complete images, loaded fonts and at least 600 ms of stable state. Each screenshot was checked against the post-capture state. Five capture-time state mismatches were rejected and retried on the same page, without additional page turns. The median interval between accepted captures was 1.449 seconds.
- All 249 saved images are distinct, 1015 x 1391 pixels, with identical crop/viewport/DPR/scroll. The PDF uses a 1110 x 1480 pixel-equivalent 3:4 canvas at 200dpi; its embedded JPEG bytes remain unchanged. Menus and progress controls were removed by offline cropping, without browser-side clipping or layout changes.
- Verified capture indices and hashes, decoded-image uniqueness, PDF page count/geometry/JPEG streams, and all nine contact sheets. Reviewed representative pages at full size. One Kindle page-label regression (screen 214: page 261; screen 215: page 260) was checked against screens 213-216: two related diagrams and continuous prose follow the correct captured order. The PDF retains that order.
- The book output folder contains only the full PDF. Full-run source images, manifest and verification reports remain in `web2ebook/work/through_two_doors_full/`; earlier diagnostic samples were cleaned up. The reader remains on the last publisher page and the capture connection has been detached.


## Repeated remote-debugging approval fix (web2ebook 2.0.3)

- Cause: library inspection used several short-lived native WebSocket scripts, closing the approved transport after each command. Chrome asks for approval for new debugging sessions.
- Added `scripts/chrome_session.mjs`: one persistent browser WebSocket, JSON-lines command transport, caller request IDs, per-command timeout, and explicit close. It never reconnects automatically, including approval expiry or browser disconnect.
- Updated skill instructions to reuse the process for inspection, navigation and execution, and preserve its session handle across continuing work. Browser security settings and user profile were not changed.
- Validation: unit checks for single transport, out-of-order replies, command timeout and approval expiry/disconnect; existing Kindle Node tests and all 14 Python tests passed. Installed skill and 21-file 2.0.3 package match source byte-for-byte.
- Live verification: same interactive process successfully listed targets, attached to the Kindle tab and executed consecutive read-only commands. Process session 38252 and attached CDP session 3FEC2BB8559118D279CFCA5D9E0AF6E6 remain available for this conversation; these IDs are transient and must not be treated as portable configuration.
- Closing Chrome/host process or explicitly ending the bridge still means a later connection may need a fresh approval; no permanent approval is promised.
- Official source: https://developer.chrome.com/blog/chrome-devtools-mcp-debug-your-browser-session
