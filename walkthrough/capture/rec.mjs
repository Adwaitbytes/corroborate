// Real browser recording: Chrome's own screencast frames of a live page, timestamped, plus a visible
// pointer that follows the real (CDP) mouse, smooth scrolling and an in-page zoom-follow camera.
// Output per take: raw/<name>/frames/*.jpg, raw/<name>/frames.txt (ffmpeg concat list), raw/<name>/marks.json.
import { mkdirSync, rmSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { launch } from './browser.mjs';

const RAW = new URL('../raw/', import.meta.url).pathname;
export const VIEWPORT = { width: 1920, height: 1080 };
// Chrome's screencast delivers frames in CSS pixels, so the viewport is the output size: 1920x1080 at 1x.
const SCALE = 1;

// The pointer lives on <html>, outside <body>, so the body zoom never scales it.
const POINTER_SCRIPT = `(() => {
  const svg = '<svg xmlns="http://www.w3.org/2000/svg" width="26" height="34" viewBox="0 0 26 34"><path d="M2 2 L2 27 L8.2 21.2 L12.4 31 L16.6 29.2 L12.5 19.6 L21 19.6 Z" fill="#0b0b0f" stroke="#fff" stroke-width="2" stroke-linejoin="round"/></svg>';
  const install = () => {
    if (document.getElementById('__rec_pointer')) return;
    const style = document.createElement('style');
    style.textContent = '#__rec_pointer{position:fixed;left:0;top:0;z-index:2147483647;pointer-events:none;transform-origin:3px 3px;transition:scale .09s ease-out;filter:drop-shadow(0 2px 3px rgba(0,0,0,.28))}#__rec_pointer.down{scale:.84}';
    document.documentElement.appendChild(style);
    const el = document.createElement('div');
    el.id = '__rec_pointer';
    el.innerHTML = svg;
    const p = window.__recPointer || { x: -100, y: -100 };
    el.style.translate = (p.x - 2) + 'px ' + (p.y - 2) + 'px';
    document.documentElement.appendChild(el);
  };
  addEventListener('mousemove', (e) => {
    window.__recPointer = { x: e.clientX, y: e.clientY };
    const el = document.getElementById('__rec_pointer');
    if (el) el.style.translate = (e.clientX - 2) + 'px ' + (e.clientY - 2) + 'px';
  }, true);
  addEventListener('mousedown', () => document.getElementById('__rec_pointer')?.classList.add('down'), true);
  addEventListener('mouseup', () => document.getElementById('__rec_pointer')?.classList.remove('down'), true);
  if (document.readyState === 'loading') addEventListener('DOMContentLoaded', install); else install();
  // Recordings show the page, not the scrollbar.
  const hide = document.createElement('style');
  hide.textContent = 'html{scrollbar-width:none}::-webkit-scrollbar{display:none}';
  (document.head || document.documentElement).appendChild(hide);
})();`;

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const ease = (t) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);

export async function startTake(name, { colorScheme = 'light' } = {}) {
  const dir = join(RAW, name);
  rmSync(dir, { recursive: true, force: true });
  mkdirSync(join(dir, 'frames'), { recursive: true });
  const browser = await launch();
  const context = await browser.newContext({ viewport: VIEWPORT, deviceScaleFactor: SCALE, locale: 'en-GB', colorScheme, timezoneId: 'Asia/Kolkata' });
  await context.addInitScript(POINTER_SCRIPT);
  const page = await context.newPage();
  const cdp = await context.newCDPSession(page);
  const frames = [];
  const marks = [];
  let pointer = { x: VIEWPORT.width * 0.62, y: VIEWPORT.height * 0.55 };

  cdp.on('Page.screencastFrame', ({ data, metadata, sessionId }) => {
    frames.push({ t: metadata.timestamp, data });
    cdp.send('Page.screencastFrameAck', { sessionId }).catch(() => {});
  });

  async function startScreencast() {
    await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 92, maxWidth: 1920, maxHeight: 1080, everyNthFrame: 1 });
  }

  const take = {
    page,
    // cssZoom enlarges dense third-party pages (GitHub, Hugging Face) the way browser zoom would.
    async goto(url, { settle = 1800, cssZoom = 0 } = {}) {
      await page.goto(url, { waitUntil: 'load', timeout: 60000 });
      if (cssZoom) await page.evaluate((z) => (document.documentElement.style.zoom = String(z)), cssZoom);
      await page.waitForTimeout(settle);
      await page.mouse.move(pointer.x, pointer.y);
    },
    async begin() {
      await startScreencast();
      await page.mouse.move(pointer.x, pointer.y);
      await sleep(400);
    },
    mark(label) {
      marks.push({ label, t: Date.now() / 1000 });
    },
    sleep,
    async moveTo(x, y, ms = 650) {
      const from = { ...pointer };
      const steps = Math.max(8, Math.round(ms / 16));
      for (let i = 1; i <= steps; i++) {
        const k = ease(i / steps);
        await page.mouse.move(from.x + (x - from.x) * k, from.y + (y - from.y) * k);
        await sleep(ms / steps);
      }
      pointer = { x, y };
    },
    async center(locator) {
      const box = await locator.boundingBox();
      if (!box) throw new Error(`no box for ${locator}`);
      return { x: box.x + box.width / 2, y: box.y + box.height / 2 };
    },
    async click(locator, { ms = 650, dwell = 260 } = {}) {
      await locator.scrollIntoViewIfNeeded();
      const { x, y } = await take.center(locator);
      await take.moveTo(x, y, ms);
      await sleep(dwell);
      await page.mouse.down();
      await sleep(90);
      await page.mouse.up();
      await sleep(120);
    },
    // A date input's day segment sits at its left edge; typing there fills dd, mm, yyyy in turn.
    async clickDay(locator, ms = 650) {
      const box = await locator.boundingBox();
      await take.moveTo(box.x + 16, box.y + box.height / 2, ms);
      await sleep(240);
      await page.mouse.down();
      await sleep(90);
      await page.mouse.up();
      await sleep(150);
    },
    async hover(locator, ms = 650) {
      const { x, y } = await take.center(locator);
      await take.moveTo(x, y, ms);
    },
    async type(text, delay = 38) {
      await page.keyboard.type(text, { delay });
    },
    // Eased scroll so the page glides instead of jumping. `target` is a page y or a locator (top offset).
    async scrollTo(target, { ms = 1100, offset = 90 } = {}) {
      const y = typeof target === 'number' ? target : await target.evaluate((el, off) => el.getBoundingClientRect().top + scrollY - off, offset);
      await page.evaluate(
        ({ y, ms }) =>
          new Promise((done) => {
            const from = scrollY;
            const to = Math.max(0, Math.min(y, document.documentElement.scrollHeight - innerHeight));
            const t0 = performance.now();
            const step = (now) => {
              const t = Math.min(1, (now - t0) / ms);
              const k = t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2;
              scrollTo(0, from + (to - from) * k);
              if (t < 1) requestAnimationFrame(step);
              else done();
            };
            requestAnimationFrame(step);
          }),
        { y, ms },
      );
      await sleep(150);
    },
    // Sticky columns move their children as the page scrolls, so re-measure until the element sits near `offset`.
    async reveal(locator, { offset = 90, ms = 1100 } = {}) {
      for (let i = 0; i < 3; i++) {
        const box = await locator.boundingBox();
        if (box && Math.abs(box.y - offset) < 40) break;
        const y = await page.evaluate(() => scrollY);
        await take.scrollTo(y + (box ? box.y : 0) - offset, { ms: i === 0 ? ms : 500 });
      }
    },
    // Zoom-follow: scale <body> so the element's centre lands at the viewport centre, clamped to the page edges.
    async zoomTo(locator, zoom = 1.5, { ms = 900, anchorY = 0.5 } = {}) {
      await locator.evaluate(
        (el, { zoom, ms, anchorY }) => {
          const body = document.body;
          const prev = body.style.transform;
          body.style.transition = 'none';
          body.style.transform = 'none';
          const r = el.getBoundingClientRect();
          const b = body.getBoundingClientRect();
          body.style.transform = prev;
          void body.offsetWidth;
          const cx = r.left + r.width / 2;
          const cy = r.top + r.height / 2;
          let tx = innerWidth / 2 - b.left - zoom * (cx - b.left);
          const ty = innerHeight * anchorY - b.top - zoom * (cy - b.top);
          tx = Math.min(-b.left, Math.max(innerWidth - b.left - zoom * b.width, tx));
          // A sticky header inside a transformed body drifts into the frame, so it steps aside while zoomed.
          const header = document.querySelector('body > header, header');
          if (header) {
            header.style.transition = 'opacity 250ms ease';
            header.style.opacity = '0';
          }
          body.style.transformOrigin = '0 0';
          body.style.transition = `transform ${ms}ms cubic-bezier(.65,0,.35,1)`;
          body.style.transform = `translate(${tx}px, ${ty}px) scale(${zoom})`;
        },
        { zoom, ms, anchorY },
      );
      await sleep(ms + 60);
    },
    async zoomOut({ ms = 800 } = {}) {
      await page.evaluate((ms) => {
        document.body.style.transition = `transform ${ms}ms cubic-bezier(.65,0,.35,1)`;
        document.body.style.transform = 'translate(0px, 0px) scale(1)';
        const header = document.querySelector('header');
        if (header) setTimeout(() => (header.style.opacity = ''), ms * 0.7);
      }, ms);
      await sleep(ms + 60);
      await page.evaluate(() => {
        document.body.style.transition = 'none';
        document.body.style.transform = '';
      });
    },
    async end({ tail = 600 } = {}) {
      await sleep(tail);
      const endT = Date.now() / 1000;
      await cdp.send('Page.stopScreencast').catch(() => {});
      await browser.close();
      if (!frames.length) throw new Error('no frames captured');
      const t0 = frames[0].t;
      const lines = [];
      frames.forEach((f, i) => {
        const file = join(dir, 'frames', `${String(i).padStart(6, '0')}.jpg`);
        writeFileSync(file, Buffer.from(f.data, 'base64'));
        const next = i + 1 < frames.length ? frames[i + 1].t : endT;
        lines.push(`file '${file}'`, `duration ${Math.max(0.001, next - f.t).toFixed(4)}`);
      });
      lines.push(`file '${join(dir, 'frames', `${String(frames.length - 1).padStart(6, '0')}.jpg`)}'`);
      writeFileSync(join(dir, 'frames.txt'), lines.join('\n') + '\n');
      const rel = marks.map((m) => ({ label: m.label, t: +(m.t - t0).toFixed(3) }));
      writeFileSync(join(dir, 'marks.json'), JSON.stringify({ duration: +(endT - t0).toFixed(3), frames: frames.length, marks: rel }, null, 2));
      console.log(`${name}: ${frames.length} frames, ${(endT - t0).toFixed(1)} s`);
      for (const m of rel) console.log(`  ${m.t.toFixed(2).padStart(7)}  ${m.label}`);
    },
  };
  return take;
}
