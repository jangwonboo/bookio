# Capture observations and manifest

## Supported browser route

Prefer `mcp__cua_repl` when it exposes the user's Chrome tab. Start with its documented entry point and read the returned APIs. Use the supported `tab.playwright`, `tab.screenshot`, and viewport capability; do not attach another browser automation system to an active tab or guess undocumented protocol methods.

If that connector is unavailable but a supported Playwright browser is available, use its documented page screenshot and viewport APIs in a separate browser session. Let the user log in there when needed; never copy cookies or credentials from another browser. A login in one browser does not imply a login in another. Initialize fresh runtime bindings each session. Save screenshot bytes through the supported local file interface, record progress after each page, and restore the viewport and close only temporary tabs created for the task.

If browser attachment itself closes or destabilizes the user's reader, stop retrying the attachment. Operate the ordinary visible tab using desktop screenshots, input and accessibility where available. Measure the page rectangle on screen, keep the desktop visible and focused, and visually check page index, loaded text/background, transitions and overlays before each capture. This route cannot assert DOM image or text-layer readiness; document the reduced observability and use the same contiguous manifest and PDF QA. Do not open another reader session only to force browser control.

The following selectors were observed on buk.io in September 2026. Inspect the current DOM before using them:

- Page indicator: two `input[type="number"]` elements showed the same current index. Visible UI also showed the total page count. The cover was index 1, but a URL `/1` corresponded to index 2; **do not derive capture indices from URL suffixes**.
- Next/previous controls: buttons containing `sui-icon[name="화살표_오른쪽"]` and `sui-icon[name="화살표_왼쪽"]`.
- Book image: an `img` inside `bukv-pdf-image`, with an adjacent `iframe.bukv_text-layer`. The book combined a background image and rendered text; downloading only the image could omit content.
- `viewer-header` was hidden when its rectangle's bottom was below or equal to 0. A central page click toggled viewer controls. Only do this after observing current state, since clicking again can reveal them.
- A visible `button.close-button` closed the side panel, but multiple close buttons existed elsewhere. Scope it to the observed visible panel.

There may be two overlapping book images, outgoing pages, and preloaded pages. DOM order alone does not prove which is active. Choose the visible centered page associated with the expected page index; ensure the transition has stopped. Use screenshot samples to verify that book text and background are both present.

## Crop and readiness

Read page geometry through read-only DOM evaluation. Given the active page rectangle `r`, use an inward-rounded crop:

```javascript
const clip = {
  x: Math.ceil(r.x),
  y: Math.ceil(r.y),
  width: Math.floor(r.right) - Math.ceil(r.x),
  height: Math.floor(r.bottom) - Math.ceil(r.y),
};
```

The screenshot byte dimensions may differ from CSS dimensions when DPR differs. Decode the first screenshot and establish canonical **pixel** dimensions. Prefer constant crop geometry; use the explicit variable-bounds procedure below only after observing genuine page-size differences. The page must fit completely on screen; do not silently crop an enlarged page at viewport edges.

Before each screenshot require:

1. The UI page indicator equals the intended index.
2. The active page image is complete with nonzero natural size, and the rendered text layer has loaded where applicable.
3. The active page identity has changed after navigation, unless intentionally recapturing the same index. Cached images can reuse a URL; inspect rendered content if identity is ambiguous.
4. Bounds are stable over consecutive observations, the page fits inside the viewport, and dimensions match the canonical crop or the explicitly recorded per-page geometry. Re-observe after viewport changes, panel toggles, navigation, and reloads.
5. Header/footer/zoom panels and side panels do not overlap the crop. Move the pointer outside the page through a supported action if screenshots include its cursor.

Use condition-based observations instead of assuming a fixed delay always suffices. Re-read current UI after interactions. Batch only the verified next/capture cycle; keep batches short enough for progress updates and interruption recovery.

Store actual screenshot bytes using the current runtime's supported file-writing interface. Detect the encoded format when choosing the extension: a returned screenshot may be JPEG even if saved under a `.png` name. The assembler uses Pillow to decode actual file content, not the extension.

## Small, observed page-size variations

Some NewPhilosopher pages measured 2638–2644 pixels wide despite a settled viewer at the same viewport. Capture the current stable book bounds, including the text overlay, and record each clip, decoded pixel size, page index, and SHA-256. Do not extend a screenshot crop into viewer controls merely to force a canonical size.

Before assembly, pad those images with white to a common canvas without stretching or trimming them. The observed run used 2650×3600 pixels with at most 12 extra pixels on either axis. These are measured examples, not defaults for every book. Choose and document a small tolerance based on the current viewer; larger unexplained changes require checking layout or recapturing. Keep raw images and a separate normalized manifest, including source dimensions and padding offsets. If normalized images are saved as JPEG, disclose that saving is lossy even though padding does not resample the image.

## Manifest schema

Write a JSON object and replace the current page's entry when recapturing it; do not append another entry for the same index. Use paths relative to the manifest directory when practical. Include the actual observed total, never the count of successful captures as a substitute.

```json
{
  "source_url": "https://buk.io/@BOOK/cover",
  "title": "Book title",
  "expected_pages": 180,
  "capture_width": 2644,
  "capture_height": 3599,
  "pages": [
    {"index": 1, "file": "001.jpg"},
    {"index": 2, "file": "002.jpg"}
  ]
}
```

This example is deliberately incomplete: a real manifest must contain exactly indices 1 through `expected_pages`. Optional per-page fields such as observed UI index, source identity, crop bounds, and timestamp are useful for recovery but are ignored by the assembler.

When resuming, confirm the same book, same canonical size, and the last completed page. Never treat a file's existence alone as proof of a successful capture. Verify it decodes and matches the manifest.
