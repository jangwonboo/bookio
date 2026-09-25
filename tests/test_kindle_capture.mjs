// Mock browser test: unknown-length runs require explicit observed-end evidence.
import assert from 'node:assert/strict';
import * as fs from 'node:fs/promises';
import os from 'node:os';
import path from 'node:path';
import { createKindleCapture } from '../skills/web2ebook/scripts/capture_kindle.mjs';

const root = await fs.mkdtemp(path.join(os.tmpdir(), 'kindle-capture-test-'));
let page = 1;
const tab = {
  playwright: { evaluate: async () => ({
    clip: { x: 10, y: 10, width: 80, height: 100 }, viewport: [100, 130],
    dpr: 1.25, content: `page-${page}`, ready: true, location: `Page ${page}`
  }) },
  ax: { pressKey: async (_, key) => { assert.equal(key, 'ArrowRight'); page++; } },
  // Only a SOF marker is needed for the adapter's JPEG dimension parser.
  screenshot: async () => Buffer.from([255,216,255,192,0,17,8,0,100,0,80,3,1,17,0,2,17,1,3,17,1,page])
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
  const saved = JSON.parse(await fs.readFile(path.join(root, 'run', 'manifest.json'), 'utf8'));
  assert.equal(saved.pages.length, 2);
  assert.equal(saved.pages[0].device_pixel_ratio, 1.25);
  console.log('PASS: explicit completion, saved progress, no extra page turn');
} finally {
  await fs.rm(root, { recursive: true, force: true });
}
