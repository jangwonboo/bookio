# Kindle in the current Chrome window

Connect to the user's existing Chrome reader through a supported, stable browser
connection. A separate automation profile is not necessarily logged in. Reuse one
approved connection throughout a batch; do not reconnect per screen. The CDP
adapter below consumes an already attached target session and does not launch or
claim a browser itself. If attaching destabilizes the reader, follow
`access-methods.md`; do not silently switch to a separate reader or desktop capture.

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

Re-observe selectors and controls before relying on this adapter. Distinguish CSS
bounds from screenshot pixels: at the tested DPR 1.25, an 812 x 1113 CSS crop
produces 1015 x 1391 pixels through CDP. Some other runtimes return CSS-sized
images. Inspect bytes and set `pixelScale` to the measured screenshot scale;
never change DPR to compensate.

```javascript
// existingSession routes CDP calls to the already-approved ordinary Chrome tab.
var fs = await import('node:fs/promises');
var settings = JSON.parse(await fs.readFile('/absolute/skill/kindle-settings.json', 'utf8'));
var { createKindleCapture, createCdpKindleTab } = await import('/absolute/skill/scripts/capture_kindle.mjs');
var tab = createCdpKindleTab({
  send: (method, params) => existingSession.send(method, params),
  python: '/absolute/venv/python' // Python with Pillow installed
});
var before = await tab.playwright.evaluate(() => {
  const r = document.querySelector('#kr-renderer').getBoundingClientRect();
  return { clip: { x: r.x, y: r.y, width: r.width, height: r.height },
    viewport: [innerWidth, innerHeight], dpr: devicePixelRatio,
    position: document.querySelector('ion-footer')?.innerText };
});
var capture = await createKindleCapture({
  tab, directory: '/absolute/work/captures/new-run',
  title: 'Title observed in the reader', sourceUrl: 'URL observed on the tab',
  count: settings.capture.default_screens,
  width: before.clip.width, height: before.clip.height,
  pixelScale: before.dpr, dpi: settings.pdf.dpi
});
console.log(await capture.captureNext());
// Inspect the saved crop and verify display stability before the remaining batch.
for (var i = 1; i < settings.capture.default_screens; i++) {
  console.log(await capture.captureNext());
}
```

The helper is a module, not a standalone browser launcher. Pass live measured CSS
width/height, never a historical target size. With persistent-module caching,
load the final helper after editing rather than retaining an earlier version.

The helper writes `001.jpg` ... and `manifest.json`, and refuses existing outputs.
Retrying the same instance after navigation/readiness failure will not turn the
page again. For a new process, inspect the last saved entry and current position;
there is no automatic resume. Restore the starting reading position by verified
previous-page actions, then check viewport and DPR equal `before`. Do not reset
the viewport or change font settings.

## Stable layout and clean captures

Capture the unchanged Chrome view once, then crop its pixels offline with
`crop_viewport.py`. Never pass a renderer `clip` to Chrome or an element-screenshot
API: in this reader that path was associated with visible layout flicker despite
unchanged DOM geometry. The adapter calls `Page.captureScreenshot` with PNG,
`fromSurface: false`, `captureBeyondViewport: false` and **no clip**. It pipes the
bytes through Pillow and saves only the renderer JPEG at Q95, without resizing.
The full viewport remains in memory; bars are excluded from the saved image.

Do not alternate capture modes, toggle CSS visibility, print media, fullscreen or
viewport emulation to extract text. Read visible text without mutations and reuse
the saved crop for OCR. The helper checks for overlapping known controls, loaded content
and identical crop, viewport, DPR and scroll before/after its single screenshot.
If controls overlap, dismiss them through the reader UI and recheck; do not trim
book content or save the obstructed page. Review the first crop visually because
new reader overlays may use different selectors.

On 2026-09-25 the user still observed transient display changes with browser-side
clipping even though 5 ms DOM sampling showed no changes. After switching to
uncropped view capture and offline cropping, three consecutive body screens of
B079KTT95K (displayed pages 6, 7, 8) held the 1014 x 1263 CSS viewport, DPR 1.25
and 812 x 1113 CSS renderer bounds, and the user reported stable layout. This
comparison implicates the previous capture path; DOM measurements alone do not
prove compositor stability or isolate which protocol flag caused the transient.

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
