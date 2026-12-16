/** Capture the visible Kindle reader through a supported Codex browser Tab.
 * No resource downloads or DOM mutations. Preserve the current viewport,
 * inspect the first screenshot, then call captureNext() for consecutive screens.
 * Capture the unchanged view once per page and crop offline; reuse it for OCR.
 */

/** Adapt one already-approved, persistent CDP session; never launch another browser.
 * send(method, params) must route to the user's existing reader target.
 */
export function createCdpKindleTab({ send, python = 'python', cropViewport }) {
  if (typeof send !== 'function') throw new Error('Provide an attached CDP session');
  const crop = cropViewport || (async (bytes, geometry) => {
    const { execFile } = await import('node:child_process');
    const { fileURLToPath } = await import('node:url');
    const helper = fileURLToPath(new URL('./crop_viewport.py', import.meta.url));
    return new Promise((resolve, reject) => {
      const child = execFile(python, [helper, '--geometry', JSON.stringify(geometry)], {
        encoding: 'buffer', maxBuffer: 64 * 1024 * 1024, windowsHide: true
      }, (error, stdout, stderr) => {
        if (error) reject(new Error(`Offline viewport crop failed: ${stderr.toString() || error.message}`));
        else resolve(stdout);
      });
      child.stdin.on('error', () => {}); // execFile reports early helper exits.
      child.stdin.end(bytes);
    });
  });
  return {
    playwright: { evaluate: async fn => {
      const response = await send('Runtime.evaluate', {
        expression: `(${fn.toString()})()`, returnByValue: true, awaitPromise: true
      });
      if (response.exceptionDetails) throw new Error(JSON.stringify(response.exceptionDetails));
      return response.result.value;
    } },
    ax: { pressKey: async (_, key) => {
      if (!['ArrowRight', 'ArrowLeft'].includes(key)) throw new Error('Unsupported page key');
      const params = { key, code: key, windowsVirtualKeyCode: key === 'ArrowRight' ? 39 : 37 };
      await send('Input.dispatchKeyEvent', { ...params, type: 'keyDown' });
      await send('Input.dispatchKeyEvent', { ...params, type: 'keyUp' });
    } },
    screenshot: async ({ clip }) => {
      const metadata = await send('Runtime.evaluate', {
        expression: '({ viewport: [innerWidth, innerHeight], pixelScale: devicePixelRatio })',
        returnByValue: true
      });
      if (metadata.exceptionDetails) throw new Error(JSON.stringify(metadata.exceptionDetails));
      const response = await send('Page.captureScreenshot', {
        format: 'png', fromSurface: false, captureBeyondViewport: false
      });
      return crop(Buffer.from(response.data, 'base64'), { clip, ...metadata.result.value });
    }
  };
}

export async function createKindleCapture({ tab, directory, title, sourceUrl,
  count = 10, width, height, dpi = 200, pixelScale = 1 }) {
  const fs = await import('node:fs/promises');
  const path = await import('node:path');
  const { createHash } = await import('node:crypto');
  const { setTimeout: delay } = await import('node:timers/promises');
  if (!path.isAbsolute(directory)) throw new Error('Use an absolute output directory');
  if (!(count === null || (Number.isSafeInteger(count) && count > 0))
      || ![width, height].every(n => Number.isSafeInteger(n) && n > 0)
      || !Number.isFinite(dpi) || dpi <= 0
      || !Number.isFinite(pixelScale) || pixelScale <= 0) throw new Error('Invalid capture settings');
  const hash = value => createHash('sha256').update(value).digest('hex');
  const manifest = { title, source_url: sourceUrl, expected_pages: count,
    capture_width: Math.round(width * pixelScale), capture_height: Math.round(height * pixelScale), dpi,
    capture_policy: 'single capture; offline renderer crop; read-only pre/post checks',
    status: 'capturing',
    pagination: 'Consecutive reader screens from the current position', pages: [] };
  await fs.mkdir(directory, { recursive: true });
  const manifestPath = path.join(directory, 'manifest.json');
  await fs.writeFile(manifestPath, JSON.stringify(manifest, null, 2), { flag: 'wx' });
  let previousContent = null;
  let pendingNavigation = false;
  let baselineLayout = null;

  async function state() {
    return tab.playwright.evaluate(() => {
      const root = document.querySelector('#kr-renderer');
      if (!root) throw new Error('Kindle renderer not found');
      const r = root.getBoundingClientRect();
      const visible = e => {
        const s = getComputedStyle(e), b = e.getBoundingClientRect();
        return s.display !== 'none' && s.visibility !== 'hidden'
          && Number(s.opacity) > 0 && b.width > 0 && b.height > 0;
      };
      const images = Array.from(root.querySelectorAll('img')).filter(visible);
      const controls = Array.from(document.querySelectorAll(
        '#top-menu-bar, #reader-header .fixed-book-title span, ion-footer, '
        + '.bottom-chrome, button.chevron, [role="dialog"], ion-modal'
      )).filter(visible).filter(e => {
        const b = e.getBoundingClientRect();
        return Math.min(b.right, r.right) > Math.max(b.left, r.left)
          && Math.min(b.bottom, r.bottom) > Math.max(b.top, r.top);
      }).map(e => e.id || e.tagName.toLowerCase() + '.' + String(e.className));
      return { clip: { x: r.x, y: r.y, width: r.width, height: r.height },
        viewport: [innerWidth, innerHeight], dpr: devicePixelRatio, scroll: [scrollX, scrollY],
        controls,
        location: document.querySelector('ion-footer')?.innerText || '',
        content: JSON.stringify({ text: root.innerText,
          images: images.map(i => [i.currentSrc, i.naturalWidth, i.naturalHeight]) }),
        ready: images.every(i => i.complete && i.naturalWidth > 0)
          && (images.length > 0 || root.innerText.trim().length > 0)
          && document.fonts.status === 'loaded' };
    });
  }

  const layoutKey = s => JSON.stringify([s.clip, s.viewport, s.dpr, s.scroll]);
  function requireCleanLayout(s) {
    if (s.controls?.length) throw new Error('Reader controls overlap the crop; dismiss via reader UI before retrying');
    if (baselineLayout !== null && layoutKey(s) !== baselineLayout)
      throw new Error('Reader layout changed; restore original bounds, viewport, DPR and scroll before retrying');
  }

  async function stableState() {
    const deadline = Date.now() + 30000;
    let lastKey = '', stableSince = 0;
    while (Date.now() < deadline) {
      const s = await state();
      const key = hash(JSON.stringify([s.content, s.clip, s.location]));
      if (s.ready && s.content !== previousContent) {
        if (key !== lastKey) { lastKey = key; stableSince = Date.now(); }
        if (Date.now() - stableSince >= 600) return s;
      } else { lastKey = ''; stableSince = 0; }
      await delay(200);
    }
    throw new Error('Reader did not settle on a new loaded screen; inspect before retrying');
  }

  function jpegSize(bytes) {
    if (bytes[0] !== 255 || bytes[1] !== 216) throw new Error('Expected JPEG screenshot');
    let k = 2;
    while (k + 8 < bytes.length) {
      if (bytes[k] !== 255) { k++; continue; }
      const marker = bytes[k + 1]; k += 2;
      if (marker === 0xd8 || marker === 0x01 || (marker >= 0xd0 && marker <= 0xd7)) continue;
      if (marker === 0xd9 || marker === 0xda) break;
      const n = bytes[k] * 256 + bytes[k + 1];
      if (n < 2) throw new Error('Invalid JPEG segment');
      if ([0xc0,0xc1,0xc2,0xc3,0xc5,0xc6,0xc7,0xc9,0xca,0xcb,0xcd,0xce,0xcf].includes(marker))
        return [bytes[k + 5] * 256 + bytes[k + 6], bytes[k + 3] * 256 + bytes[k + 4]];
      k += n;
    }
    throw new Error('JPEG dimensions not found');
  }

  return { manifest,
    async finish(endEvidence) {
      if (count !== null) throw new Error('Fixed-count runs finalize automatically');
      if (!manifest.pages.length || typeof endEvidence !== 'string' || !endEvidence.trim())
        throw new Error('Provide observed reader end-of-book evidence before finalizing');
      manifest.expected_pages = manifest.pages.length;
      manifest.status = 'complete';
      manifest.end_evidence = endEvidence;
      await fs.writeFile(manifestPath, JSON.stringify(manifest, null, 2));
      return { pages: manifest.pages.length, status: manifest.status };
    },
    async captureNext() {
      const index = manifest.pages.length + 1;
      if (manifest.status === 'complete' || (count !== null && index > count))
        throw new Error('Requested capture count already complete');
      // Advance only after the prior page has been saved successfully.
      if (index > 1 && !pendingNavigation) {
        pendingNavigation = true;
        await tab.ax.pressKey(null, 'ArrowRight');
      }
      const s = await stableState();
      requireCleanLayout(s);
      const { x, y } = s.clip;
      if (s.clip.width !== width || s.clip.height !== height || x < 0 || y < 0
          || x + width > s.viewport[0] || y + height > s.viewport[1])
        throw new Error('Renderer bounds changed; inspect without changing viewport');
      baselineLayout ??= layoutKey(s);
      const bytes = await tab.screenshot({ clip: s.clip });
      const confirmation = await state();
      requireCleanLayout(confirmation);
      if (!confirmation.ready || confirmation.content !== s.content || confirmation.location !== s.location)
        throw new Error('Rendered screen changed during capture; retry without advancing');
      const dimensions = jpegSize(bytes);
      if (dimensions[0] !== manifest.capture_width || dimensions[1] !== manifest.capture_height)
        throw new Error('Screenshot pixel size differs from target; check browser scale');
      const digest = hash(bytes);
      if (manifest.pages.some(p => p.sha256 === digest)) throw new Error('Duplicate screenshot');
      const file = `${String(index).padStart(3, '0')}.jpg`;
      await fs.writeFile(path.join(directory, file), bytes, { flag: 'wx' });
      manifest.pages.push({ index, file, sha256: digest, location: s.location,
        clip: s.clip, viewport: s.viewport, device_pixel_ratio: s.dpr, scroll: s.scroll,
        captured_at: new Date().toISOString() });
      if (count !== null && index === count) manifest.status = 'complete';
      await fs.writeFile(manifestPath, JSON.stringify(manifest, null, 2));
      previousContent = s.content;
      pendingNavigation = false;
      return { index, file, bytes: bytes.length, location: s.location };
    }
  };
}
