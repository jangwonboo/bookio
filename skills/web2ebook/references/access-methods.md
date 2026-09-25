# Browser connection and ordinary-tab desktop control

These are two ways to operate the same user-visible reader. The output pipeline should consume the same ordered captures and visible text regardless of which control method succeeds.

| Capability | Connected browser tab | Ordinary tab through desktop UI |
| --- | --- | --- |
Screenshot and page turns | Yes; tab screenshot and browser actions | Yes; screen capture, click and key input |
Exact DOM text, markup, and image loading state | Usually available when exposed by the reader | Not available from screen control; Windows UI Automation may expose plain text |
Page rectangle and overlay detection | DOM geometry and visual confirmation | Measured screen crop and visual confirmation |
Viewport size/DPR control | Supported where the browser runtime allows it | Window resizing may be possible, but virtual viewport/DPR controls are unavailable |
Session stability | A connection can disturb some reader sessions | Avoids attaching a debugger to the reader tab, but depends on the visible desktop and focus |
Background/unattended capture | Sometimes possible after observed readiness checks | Keep desktop unlocked, visible, and focused; verify every batch |

An ordinary tab is user-created. An agent-created automation tab may be ephemeral; an existing ordinary tab can also be claimed for browser control. Claiming is a control attachment, not a different book format or a guarantee of a separate login profile. On the observed Aladin session, claiming the reader tab immediately made it disappear, while claiming a catalog tab worked. This is an observation, not proof of Aladin's cause or a universal rule for every Aladin book. Repeatedly claiming a reader that has already closed is not a useful retry.

Select the control method per live reader, not globally by publisher. Try the supported browser connection only when the tab is stable and it materially improves capture. If it closes or destabilizes a reader, preserve the ordinary user tab and switch to visible desktop actions. On Windows, UI Automation can supply displayed text through a Document text pattern, but it may flatten bold/italic or expose only currently loaded sections. Cross-check text against screenshots and do not infer missing style. Do not claim a desktop capture has DOM-level readiness checks.

For Kindle, inspect `#kr-renderer` and its crop when connected; otherwise measure the renderer on the visible screen and keep the current window, zoom, and font settings. For Bookio, connected control is especially helpful for page index, active image and text-layer readiness; a desktop fallback must verify these visually or through accessibility before each capture. For Aladin, use its visible page bounds and accessibility text if available; keep screenshots for figures, chapter boundaries and text checks. Re-observe controls on every new book or site version.
