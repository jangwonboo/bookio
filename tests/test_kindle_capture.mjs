// Mock browser test: unknown-length runs require explicit observed-end evidence.
import assert from 'node:assert/strict';
import * as fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { createKindleCapture, createCdpKindleTab } from '../skills/web2ebook/scripts/capture_kindle.mjs';

const root = await fs.mkdtemp(path.join(os.tmpdir(), 'kindle-capture-test-'));
let page = 1;
let screenshotCalls = 0;
let layoutChanged = false;
let changeDuringScreenshot = false;
let controls = [];
const tab = {
  playwright: { evaluate: async () => ({
    clip: { x: 10, y: 10, width: 80, height: 100 }, viewport: [layoutChanged ? 90 : 100, 130],
    dpr: 1.25, scroll: [0, 0], controls,
    content: `page-${page}`, ready: true, location: `Page ${page}`
  }) },
  ax: { pressKey: async (_, key) => { assert.equal(key, 'ArrowRight'); page++; } },
  // Only a SOF marker is needed for the adapter's JPEG dimension parser.
  screenshot: async () => {
    screenshotCalls++;
    if (changeDuringScreenshot) layoutChanged = true;
    return Buffer.from([255,216,255,192,0,17,8,0,100,0,80,3,1,17,0,2,17,1,3,17,1,page]);
  }
};
try {
  const capture = await createKindleCapture({ tab, directory: path.join(root, 'run'),
    title: 'Synthetic', sourceUrl: 'https://example.invalid', count: null, width: 80, height: 100 });
  await capture.captureNext();
  await capture.captureNext();
  assert.equal(capture.manifest.status, 'capturing');
  assert.equal(capture.manifest.expected_pages, null);
  await assert.rejects(capture.finish(''), /end-of-book evidence/);
  await capture.finish('Mock reader explicitly reports the final page');
  assert.equal(capture.manifest.expected_pages, 2);
  assert.equal(capture.manifest.status, 'complete');
  await assert.rejects(capture.captureNext(), /already complete/);
  assert.equal(page, 2);
  assert.equal(screenshotCalls, 2, 'Exactly one screenshot per saved page');
  const saved = JSON.parse(await fs.readFile(path.join(root, 'run', 'manifest.json'), 'utf8'));
  assert.equal(saved.pages.length, 2);
  assert.equal(saved.pages[0].device_pixel_ratio, 1.25);
  console.log('PASS: explicit completion, saved progress, no extra page turn');

  page = 1;
  const guarded = await createKindleCapture({ tab, directory: path.join(root, 'guarded'),
    title: 'Synthetic', sourceUrl: 'https://example.invalid', count: 2, width: 80, height: 100 });
  controls = ['top-menu-bar'];
  await assert.rejects(guarded.captureNext(), /controls overlap/);
  assert.equal(screenshotCalls, 2, 'An obstructed crop must not be captured');
  controls = [];
  await guarded.captureNext();
  changeDuringScreenshot = true;
  await assert.rejects(guarded.captureNext(), /layout changed/);
  assert.equal(guarded.manifest.pages.length, 1);
  await assert.rejects(fs.access(path.join(root, 'guarded', '002.jpg')));
  assert.equal(page, 2);
  changeDuringScreenshot = false;
  layoutChanged = false;
  await guarded.captureNext();
  assert.equal(page, 2, 'Retry after layout failure must not advance again');
  assert.equal(guarded.manifest.status, 'complete');
  console.log('PASS: overlapping controls and capture-time layout changes reject unsaved pages; retry preserves position');

  const commands = [];
  const crops = [];
  const adapted = createCdpKindleTab({ send: async (method, params) => {
    commands.push({ method, params });
    if (method === 'Runtime.evaluate') return { result: { value: { viewport: [100, 130], pixelScale: 1.25 } } };
    return { data: Buffer.from('screenshot').toString('base64') };
  }, cropViewport: async (bytes, geometry) => { crops.push(geometry); return bytes; } });
  const clip = { x: 10, y: 10, width: 80, height: 100 };
  assert.equal((await adapted.screenshot({ clip })).toString(), 'screenshot');
  assert.equal(commands[0].method, 'Runtime.evaluate');
  assert.deepEqual(commands.slice(1), [{ method: 'Page.captureScreenshot', params: {
    format: 'png', fromSurface: false, captureBeyondViewport: false
  } }]);
  assert.deepEqual(crops, [{ clip, viewport: [100, 130], pixelScale: 1.25 }]);
  await assert.rejects(adapted.ax.pressKey(null, 'F11'), /Unsupported/);
  await adapted.ax.pressKey(null, 'ArrowRight');
  assert.deepEqual(commands.slice(2).map(c => c.params.type), ['keyDown', 'keyUp']);
  console.log('PASS: CDP captures the unchanged view without a browser clip; crop runs offline');
} finally {
  await fs.rm(root, { recursive: true, force: true });
}
