# Kindle in the current Chrome window

Initialize the supported browser runtime using its current tool documentation.
Select the user's Chrome and name the session. If the actual Kindle tab remains
stable when claimed from the returned open-tabs list, keep the real Tab object
for the browser adapter below. A separate automation browser may be empty and
is not necessarily the user's logged-in browser. Read the screenshot API
documentation; do not assume old session bindings exist. If claiming closes or
destabilizes the reader, leave it unclaimed and use the ordinary visible tab via
desktop screenshot, input and accessibility. The JavaScript helper below needs
a claimed Tab; for desktop capture, write the same complete ordered manifest
with measured renderer bounds and verify page changes visually before using
`build_kindle_pdf.py`.

Observed on read.amazon.com on 2026-09-24:

- `#kr-renderer` is the rendered book rectangle. Read its boundingClientRect.
- Rendered images under it expose `complete`, `naturalWidth`, `naturalHeight`
  and `currentSrc` for readiness/identity checks only; do not fetch their URLs.
- `ion-footer` shows Location or Page progress. One large screen can span several
  printed pages; front matter may use locations instead of page numbers.
- `#reader-header`, `button.chevron` and bookmark controls must stay outside the
  crop or be hidden using reader UI. Move the pointer outside the crop.
- ArrowRight advances, ArrowLeft returns. Inspect after each interaction. Do not
  blindly send a second key after a failed capture.
- `.kg-spinner` can remain visibly styled after loading; its mere existence or
  rectangle is not a reliable loading gate. Use loaded content and image stability.
- The browser's read-only evaluate scope does not support every native DOM method
  (for example `getAnimations` was unavailable). Do not mutate the DOM or reader.

Re-observe selectors and controls before relying on this adapter. At the saved
example DPR 1.25, the screenshot returned **CSS-sized** 812 x 1113 pixels, not
1015 x 1391. Inspect screenshot bytes and measure; never change DPR to compensate.
If the tool uses different screenshot scaling, adapt its geometry checks while
preserving the current viewport and image pixels.

```javascript
// tab is the claimed Kindle Tab; browser/runtime setup is already complete.
var fs = await import('node:fs/promises');
var settings = JSON.parse(await fs.readFile('/absolute/skill/kindle-settings.json', 'utf8'));
var before = await tab.playwright.evaluate(() => {
  const r = document.querySelector('#kr-renderer').getBoundingClientRect();
  return { clip: { x: r.x, y: r.y, width: r.width, height: r.height },
    viewport: [innerWidth, innerHeight], dpr: devicePixelRatio,
    position: document.querySelector('ion-footer')?.innerText };
});
// Capture/inspect a sample, verify clean crop and its actual pixel dimensions.
var { createKindleCapture } = await import('/absolute/skill/scripts/capture_kindle.mjs');
var capture = await createKindleCapture({
  tab, directory: '/absolute/work/captures/new-run',
  title: 'Title observed in the reader', sourceUrl: 'URL observed on the tab',
  count: settings.capture.default_screens,
  width: before.clip.width, height: before.clip.height, dpi: settings.pdf.dpi
});
for (var i = 0; i < settings.capture.default_screens; i++) {
  console.log(await capture.captureNext());
}
```

The helper is a module for the supported Codex browser runtime, not a standalone
Playwright launcher. It expects CSS-sized JPEG screenshots and fails closed if
their measured pixel size differs. Pass live measured width/height, never the old
1980 x 2640 values. With persistent-module caching, load the final helper after
editing; do not accidentally keep an earlier imported version.

The helper writes `001.jpg` ... and `manifest.json`, and refuses existing outputs.
Retrying the same instance after navigation/readiness failure will not turn the
page again. For a new process, inspect the last saved entry and current position;
there is no automatic resume. Restore the starting reading position by verified
previous-page actions, then check viewport and DPR equal `before`. Do not reset
the viewport or change font settings.

## Explicit full-book requests

Use `count: null` to collect an unknown number of screens in small batches. Start
at the cover for an explicit whole-book request, recording and later restoring
the user's original position. Keep the current window and font settings.
After the reader visibly confirms the end (for example final progress plus no
available next-page action), inspect the final screenshot and call
`await capture.finish('Observed end evidence ...')`. This records the actual
count and marks the manifest complete. A timeout, unchanged screenshot or absent
auto-hidden arrow alone is **not** end-of-book evidence. Never finalize a stalled
partial run as a complete book. The PDF builder rejects an unfinalized manifest.
