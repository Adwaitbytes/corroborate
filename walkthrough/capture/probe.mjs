// Dev aid: list a page's headings and controls with their page coordinates, and save a screenshot.
import { launch } from './browser.mjs';

const [url, shot] = process.argv.slice(2);
const browser = await launch();
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
await page.goto(url, { waitUntil: 'load' });
await page.waitForTimeout(2500);
const lines = await page.$$eval('button, input, a, select, textarea, [role=tab], h1, h2, h3, figure, svg[role=img], table', (els) =>
  els.map((e) => {
    const r = e.getBoundingClientRect();
    const label = (e.innerText || e.value || e.getAttribute('aria-label') || e.getAttribute('placeholder') || '').trim();
    return `${e.tagName} ${e.getAttribute('type') || ''} [${label.slice(0, 70).replace(/\n/g, ' ')}] ${Math.round(r.x)},${Math.round(r.y + scrollY)} ${Math.round(r.width)}x${Math.round(r.height)}`;
  }),
);
console.log(lines.join('\n'));
console.log('scrollHeight', await page.evaluate(() => document.documentElement.scrollHeight));
if (shot) await page.screenshot({ path: shot });
await browser.close();
