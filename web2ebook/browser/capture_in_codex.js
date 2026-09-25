/*
 * The capture engine used for volumes 01-03, formatted for reuse.
 * Run this file's declarations inside Codex cua_repl, after its documented setup.
 * tab must be a supported Codex browser Tab; this is NOT standalone Playwright.
 * Only rendered screenshots are saved. No book-resource fetch/decryption occurs.
 * Factory validation and resume checks were added when packaging the source.
 */

async function createCaptureEngine({ tab, directory, manifest, resume = false }) {
  const fs = await import('node:fs/promises');
  const crypto = await import('node:crypto');
  const path = await import('node:path');
  if (!path.isAbsolute(directory)) throw new Error('directory must be absolute');
  for (const name of ['expected_pages', 'capture_width', 'capture_height']) {
    if (!Number.isSafeInteger(manifest[name]) || manifest[name] < 1) {
      throw new Error('Invalid manifest field: ' + name);
    }
  }
  if (typeof manifest.source_url !== 'string' || !manifest.source_url) {
    throw new Error('source_url is required');
  }
  const dir = directory.replace(/\\/g, '/').replace(/\/$/, '');
  let data = JSON.parse(JSON.stringify(manifest));
  const manifestPath = dir + '/raw-manifest.json';
  let saved = null;
  try {
    saved = JSON.parse(await fs.readFile(manifestPath, 'utf8'));
  } catch (error) {
    if (error.code !== 'ENOENT') throw error;
  }
  if (saved) {
    if (!resume) throw new Error('Existing captures found; explicitly use resume: true');
    for (const name of ['source_url', 'expected_pages', 'capture_width', 'capture_height']) {
      if (saved[name] !== manifest[name]) throw new Error('Resume mismatch: ' + name);
    }
    data = saved;
  } else if (data.pages?.length) {
    throw new Error('A new manifest must start with an empty pages array');
  }
  data.pages ??= [];

  const engine = {
    tab,
    fs,
    crypto,
    dir,
    manifest: data,

    jpegSize(bytes) {
      if (bytes[0] !== 255 || bytes[1] !== 216) {
        throw new Error('Expected JPEG screenshot; inspect the current tool format');
      }
      let k = 2;
      while (k + 8 < bytes.length) {
        if (bytes[k] !== 255) { k++; continue; }
        const marker = bytes[k + 1];
        k += 2;
        if (marker === 0xd8 || marker === 0x01 || (marker >= 0xd0 && marker <= 0xd7)) continue;
        if (marker === 0xd9 || marker === 0xda) break;
        const n = bytes[k] * 256 + bytes[k + 1];
        if (n < 2) throw new Error('Invalid JPEG segment length');
        if ([0xc0, 0xc1, 0xc2, 0xc3, 0xc5, 0xc6, 0xc7, 0xc9, 0xca, 0xcb, 0xcd, 0xce, 0xcf].includes(marker)) {
          return [bytes[k + 5] * 256 + bytes[k + 6], bytes[k + 3] * 256 + bytes[k + 4]];
        }
        k += n;
      }
      throw new Error('JPEG dimensions unavailable');
    },

    async state() {
      return await this.tab.playwright.evaluate(() => {
        const images = Array.from(document.querySelectorAll(
          'bukv-pdf-page.bukv_is-active bukv-pdf-image img'
        )).filter(e => e.getBoundingClientRect().width > 0 && getComputedStyle(e).visibility === 'visible');
        const e = images.length === 1 ? images[0] : null;
        const r = e?.getBoundingClientRect();
        const h = document.querySelector('viewer-header')?.getBoundingClientRect();
        return {
          indices: Array.from(document.querySelectorAll('input[type="number"]')).map(e => Number(e.value)),
          totals: Array.from(document.querySelectorAll('input[type="number"]')).map(e =>
            Number(e.parentElement.innerText.match(/\/\s*(\d+)/)?.[1])),
          src: e?.getAttribute('src'),
          loaded: !!e?.complete && e?.naturalWidth > 0,
          natural: [e?.naturalWidth, e?.naturalHeight],
          rect: r ? { x: r.x, y: r.y, width: r.width, height: r.height, right: r.right, bottom: r.bottom } : null,
          clip: r ? {
            x: Math.ceil(r.x), y: Math.ceil(r.y),
            width: Math.floor(r.right) - Math.ceil(r.x),
            height: Math.floor(r.bottom) - Math.ceil(r.y)
          } : null,
          viewport: [innerWidth, innerHeight, devicePixelRatio],
          headerBottom: h?.bottom ?? 0,
          panelOpen: Array.from(document.querySelectorAll('button.close-button')).some(e =>
            getComputedStyle(e).visibility === 'visible' && e.getBoundingClientRect().width > 0)
        };
      });
    },

    async save(expected, priorSrc) {
      let last = '', stableSince = 0, state;
      const deadline = Date.now() + 15000;
      while (Date.now() < deadline) {
        state = await this.state();
        const r = state.rect, c = state.clip;
        const valid = state.indices.length > 0
          && state.indices.every(n => n === expected)
          && state.totals.length > 0
          && state.totals.every(n => n === this.manifest.expected_pages)
          && state.loaded && state.src !== priorSrc && state.viewport[2] === 1
          && !state.panelOpen && state.headerBottom <= 0
          && c?.width === this.manifest.capture_width && c?.height === this.manifest.capture_height
          && r.x >= 0 && r.y >= 0 && r.right <= state.viewport[0] && r.bottom <= state.viewport[1];
        const key = valid ? JSON.stringify([state.src, c, r]) : '';
        if (key && key === last) {
          if (Date.now() - stableSince >= 180) break;
        } else {
          last = key;
          stableSince = Date.now();
        }
      }
      if (!last || Date.now() >= deadline) {
        throw new Error('Page readiness failed ' + expected + ' ' + JSON.stringify(state));
      }
      const frameInfo = await this.tab.playwright.frameLocator(
        'bukv-pdf-page.bukv_is-active bukv-pdf-image:visible iframe.bukv_text-layer'
      ).locator('body').evaluate(e => ({
        textLength: e.textContent.length,
        fontsReady: e.ownerDocument.fonts.status === 'loaded'
      }));
      if (!frameInfo.fontsReady) throw new Error('Fonts not ready ' + expected);

      const bytes = await this.tab.screenshot({ clip: state.clip });
      const size = this.jpegSize(bytes);
      if (size[0] !== this.manifest.capture_width || size[1] !== this.manifest.capture_height) {
        throw new Error('Unexpected screenshot size ' + size);
      }
      const after = await this.state();
      if (!after.indices.length || !after.indices.every(n => n === expected)
          || after.src !== state.src || JSON.stringify(after.clip) !== JSON.stringify(state.clip)) {
        throw new Error('Page changed during screenshot');
      }
      const relative = 'raw/' + String(expected).padStart(3, '0') + '.jpg';
      await this.fs.writeFile(this.dir + '/' + relative, bytes);
      const entry = {
        index: expected, file: relative, bytes: bytes.length,
        sha256: this.crypto.createHash('sha256').update(bytes).digest('hex'),
        src: state.src, clip: state.clip, natural: state.natural,
        frameTextLength: frameInfo.textLength, captured_at: new Date().toISOString()
      };
      this.manifest.pages = this.manifest.pages.filter(p => p.index !== expected);
      this.manifest.pages.push(entry);
      this.manifest.pages.sort((a, b) => a.index - b.index);
      await this.fs.writeFile(this.dir + '/raw-manifest.pending.json', JSON.stringify(this.manifest, null, 2));
      await this.fs.rename(this.dir + '/raw-manifest.pending.json', this.dir + '/raw-manifest.json');
      return entry;
    },

    async batch(limit = 20) {
      const started = Date.now(), out = [];
      for (let i = 0; i < limit; i++) {
        const lastPage = this.manifest.pages.at(-1)?.index || 0;
        if (lastPage >= this.manifest.expected_pages) break;
        const before = await this.state(), next = lastPage + 1;
        if (!before.indices.length) throw new Error('No page indicator found');
        if (before.indices.every(n => n === lastPage)) {
          await this.tab.playwright.locator('button').filter({
            has: this.tab.playwright.locator('sui-icon[name="화살표_오른쪽"]')
          }).click();
        } else if (!before.indices.every(n => n === next)) {
          throw new Error('Unexpected page ' + JSON.stringify(before.indices));
        }
        let entry;
        for (let attempt = 1; attempt <= 3; attempt++) {
          try {
            entry = await this.save(next, before.indices[0] === lastPage ? before.src : undefined);
            break;
          } catch (error) {
            const now = await this.state();
            if (attempt === 3 || !now.indices.length || !now.indices.every(n => n === next)) throw error;
          }
        }
        out.push({ page: entry.index, bytes: entry.bytes, text: entry.frameTextLength });
        if (Date.now() - started > 38000) break;
      }
      return {
        volume: this.manifest.volume, saved: this.manifest.pages.length,
        total: this.manifest.expected_pages, elapsed_seconds: (Date.now() - started) / 1000,
        pages: out
      };
    }
  };

  for (const [position, entry] of data.pages.entries()) {
    if (entry.index !== position + 1 || entry.index > data.expected_pages
        || entry.file !== 'raw/' + String(entry.index).padStart(3, '0') + '.jpg') {
      throw new Error('Resume manifest must contain an ordered, uninterrupted page prefix');
    }
    const bytes = await fs.readFile(dir + '/' + entry.file);
    if (crypto.createHash('sha256').update(bytes).digest('hex') !== entry.sha256) {
      throw new Error('Saved image changed: ' + entry.file);
    }
    const [width, height] = engine.jpegSize(bytes);
    if (width !== data.capture_width || height !== data.capture_height) {
      throw new Error('Saved image size mismatch: ' + entry.file);
    }
  }
  await fs.mkdir(dir + '/raw', { recursive: true });
  return engine;
}

// This conditional enables local mock tests without depending on Codex globals.
if (typeof module !== 'undefined' && module.exports) {
  module.exports = { createCaptureEngine };
}
