# Acquire from a live web reader

The site-specific browser adapter is deliberately not hard-coded in this skill. Observe the current tab before choosing an extraction route. If the visible reader exposes text nodes, record their reading order and any reliable headings, emphasis, captions and alt text. A text-only `NNN.txt` loses style; `NNN.md` can carry style after review. If the visible text is an image or canvas, capture the rendered content with the supported browser tool and use OCR. When direct text or illustration extraction needs a screenshot fallback, capture the entire requested range and follow the mandatory PDF retention rule in `SKILL.md`, using the shared contract below. When a site mixes text and illustrations, keep both the text and screenshots for checking.

For each requested reader screen, record a sequential index, current URL/position, capture rectangle, actual pixel dimensions, source SHA-256, and any text source. Exclude browser chrome, progress controls and overlays only after visually checking the crop. Avoid duplicate, stale, partly loaded and clipped screens. Check the first sample before a batch, then verify the last screen and any chapter boundary. Preserve the reader's viewport, zoom, font settings and original position when feasible. Browser selectors and page-turn controls must be re-observed for each site; Kindle and buk.io controls are not generic defaults.

For Kindle, acquire the unchanged browser viewport without a screenshot clip and crop the saved pixels offline as described in `kindle-capture.md`. Do not hide/show reader bars or switch capture modes between PDF and text/OCR acquisition. An unchanged DOM rectangle alone does not rule out capture-time display flicker.

The offline scripts accept numbered screenshot files and an optional directory of same-numbered `.md`/`.txt` files. They do not log in, navigate, download hidden resources, or capture pages by themselves. For Bookio or Kindle, follow the site-specific reference linked from `SKILL.md` and use its bundled capture helpers where applicable. Do not bundle credentials, books, screenshots, or captured text in a reusable skill package.

## Shared capture contract for the image-PDF route

The generic PDF builder consumes a task-local manifest, independent of whether screenshots came from a connected browser tab or ordinary visible desktop. Record the control method and end evidence for audit. The required builder fields are `expected_pages`, uniform `capture_width` and `capture_height`, and `pages` with exactly one `index` and relative `file` for every requested screen. Complete a whole-book manifest only after observing the reader's actual end; for a sample, record the requested range and final sample index. Do not include trailing blank screens, rating dialogs, or browser controls as book pages.

```json
{
  "title": "Observed title",
  "source_url": "https://example.invalid/reader",
  "control_method": "connected-browser or visible-desktop",
  "range": "whole-book or observed sample range",
  "end_evidence": "Next disabled on final reader screen",
  "expected_pages": 2,
  "capture_width": 1200,
  "capture_height": 1600,
  "pages": [
    {"index": 1, "file": "0001.png"},
    {"index": 2, "file": "0002.png"}
  ]
}
```

Keep per-screen source hash, position and crop bounds in this manifest when available. Before building, confirm actual image dimensions and every source file; the builder rejects gaps and duplicate decoded pixels. If real page bounds differ, normalize to a common canvas by adding only reviewed whitespace and record the raw and normalized dimensions. Never stretch a screenshot to make a DPI claim.
