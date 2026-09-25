// Local mocks only: this test never connects to a browser or website.
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const { createCaptureEngine } = require('../browser/capture_in_codex.js');

// A synthetic SOF header for the dimension parser, not a book image.
const jpeg = Buffer.from([
  0xff, 0xd8, 0xff, 0xc0, 0, 17, 8, 0, 32, 0, 16,
  3, 1, 0x11, 0, 2, 0x11, 0, 3, 0x11, 0, 0xff, 0xd9
]);

async function main() {
  const work = path.resolve('work');
  await fs.mkdir(work, { recursive: true });
  const directory = await fs.mkdtemp(path.join(work, 'capture-engine-test-'));
  let current = 1, clicks = 0, shots = 0;
  const tab = {
    screenshot: async () => {
      shots++;
      if (shots === 1) throw new Error('Simulated capture timeout');
      return jpeg;
    },
    playwright: {
      locator: () => ({ filter: () => ({ click: async () => { current++; clicks++; } }) }),
      frameLocator: () => ({ locator: () => ({ evaluate: async () => ({ textLength: 20, fontsReady: true }) }) })
    }
  };
  const manifest = {
    source_url: 'https://example.invalid/synthetic', title: 'Synthetic fixture',
    volume: 1, expected_pages: 2, capture_width: 16, capture_height: 32, pages: []
  };
  const state = async () => ({
    indices: [current, current], totals: [2, 2], src: 'synthetic:' + current,
    loaded: true, natural: [16, 32],
    rect: { x: 1, y: 0, width: 16, height: 32, right: 17, bottom: 32 },
    clip: { x: 1, y: 0, width: 16, height: 32 },
    viewport: [100, 100, 1], headerBottom: -7, panelOpen: false
  });
  const engine = await createCaptureEngine({ tab, directory, manifest });
  engine.state = state;
  const result = await engine.batch(2);
  assert.equal(result.saved, 2);
  assert.equal(clicks, 1, 'Retry must not click the next-page button again');
  assert.equal(shots, 3, 'First screenshot retried once, then second page saved');
  const saved = JSON.parse(await fs.readFile(path.join(directory, 'raw-manifest.json'), 'utf8'));
  assert.deepEqual(saved.pages.map(p => p.index), [1, 2]);
  assert.equal(saved.pages[0].sha256.length, 64);

  await assert.rejects(createCaptureEngine({ tab, directory, manifest }), /Existing captures/);
  const resumed = await createCaptureEngine({ tab, directory, manifest, resume: true });
  assert.equal(resumed.manifest.pages.length, 2);
  await assert.rejects(createCaptureEngine({
    tab, directory, manifest: { ...manifest, source_url: 'https://example.invalid/different' }, resume: true
  }), /Resume mismatch/);

  current = 7;
  const wrong = await createCaptureEngine({ tab, directory: path.join(directory, 'wrong-page'), manifest });
  wrong.state = state;
  await assert.rejects(wrong.batch(1), /Unexpected page/);
  assert.equal(clicks, 1, 'Unexpected page must not advance');

  current = 1;
  const changingTab = { ...tab, screenshot: async () => { current = 2; return jpeg; } };
  const changed = await createCaptureEngine({ tab: changingTab, directory: path.join(directory, 'changed-page'), manifest });
  changed.state = state;
  await assert.rejects(changed.save(1), /Page changed during screenshot/);
  assert.equal(changed.manifest.pages.length, 0);

  await fs.writeFile(path.join(directory, 'raw/001.jpg'), Buffer.from('changed fixture'));
  await assert.rejects(createCaptureEngine({ tab, directory, manifest, resume: true }), /Saved image changed/);
  console.log('PASS: timeout retry, navigation, atomic manifest, resume, wrong page, changing page, tamper detection');
}

main().catch(error => { console.error(error); process.exitCode = 1; });
