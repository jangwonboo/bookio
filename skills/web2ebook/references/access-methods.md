# Browser connection and ordinary-tab desktop control

These are two ways to operate the same user-visible reader. The output pipeline should consume the same ordered captures and visible text regardless of which control method succeeds.

## Keep one approved Chrome connection

Chrome's ordinary-profile remote debugging approval applies to a connection, not
each page command. Repeated short-lived WebSocket scripts can repeatedly prompt
the user. Reuse the same approved transport for inspection, library navigation,
tab attachment and the requested task. Do not open parallel browser clients or
reconnect for status checks. On a command timeout, inspect live state through the
same connection before retrying an action that might already have succeeded.

If no persistent browser tool is available, run the packaged JSON-lines bridge
once in an interactive process (Node 22+ with built-in WebSocket):

```text
node <skill>/scripts/chrome_session.mjs [path/to/DevToolsActivePort]
```

In Codex, launch with `exec_command(tty: true)` and keep the returned process
session ID. Send subsequent commands with `write_stdin` to that SAME session,
ending each JSON command with a newline. Do not pipe a finite script into the
bridge: stdin closing also closes Chrome's connection. Wait for `event: ready`;
if approval is pending, keep this process alive rather than starting another.

```json
{"id":"tabs","method":"Target.getTargets"}
{"id":"attach","method":"Target.attachToTarget","params":{"targetId":"observed-target-id","flatten":true}}
{"id":"title","method":"Runtime.evaluate","sessionId":"returned-session-id","params":{"expression":"document.title","returnByValue":true}}
{"id":"status","action":"status"}
```

Replies preserve the caller's `id`. The bridge creates one browser WebSocket,
keeps it open between commands and never automatically reconnects. A protocol
command timeout leaves the connection open. Approval expiry or browser closure
ends the bridge; report that condition before deliberately starting a new one.
Preserve its process/session handle in handoff notes if continuing browser work.
Send `{"id":"end","action":"close"}` when browser work is finished. Closing
the connection, Chrome or its host process means a future connection may need
approval again. Do not promise permanent approval or change Chrome security
settings to suppress the dialog.

Official explanation: [Chrome DevTools MCP existing-browser sessions](https://developer.chrome.com/blog/chrome-devtools-mcp-debug-your-browser-session).

## Control methods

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
