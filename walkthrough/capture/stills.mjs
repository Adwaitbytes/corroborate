// Renders chapter cards and caption pills to 1920x1080 PNGs (captions on a transparent background).
// Usage: node capture/stills.mjs edit/edit.json [out-dir]  ->  card-<id>.png, cap-<n>.png in build/stills (or out-dir)
import { mkdirSync, readFileSync } from 'node:fs';
import { launch } from './browser.mjs';

const root = new URL('../', import.meta.url).pathname;
const edit = JSON.parse(readFileSync(process.argv[2], 'utf8'));
const out = process.argv[3] ?? `${root}build/stills`;
mkdirSync(out, { recursive: true });

const fonts = `
@font-face { font-family: 'Geist'; src: url('file://${root}assets/fonts/Geist-400.ttf'); font-weight: 400; }
@font-face { font-family: 'Geist'; src: url('file://${root}assets/fonts/Geist-500.ttf'); font-weight: 500; }
@font-face { font-family: 'Geist'; src: url('file://${root}assets/fonts/Geist-600.ttf'); font-weight: 600; }
@font-face { font-family: 'Geist Mono'; src: url('file://${root}assets/fonts/GeistMono-500.ttf'); font-weight: 500; }
@font-face { font-family: 'Instrument Serif'; src: url('file://${root}assets/fonts/InstrumentSerif-400.ttf'); }
@font-face { font-family: 'Instrument Serif'; src: url('file://${root}assets/fonts/InstrumentSerif-400-italic.ttf'); font-style: italic; }
:root { --ink: #0E1440; --parchment: #F2E8D5; --ultramarine: #1E3BD6; }
* { box-sizing: border-box; margin: 0; }
html, body { width: 1920px; height: 1080px; }
`;

const esc = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;');
// Card markup: *text* -> italic serif emphasis.
const rich = (s) => esc(s).replace(/\*(.+?)\*/g, '<em>$1</em>');

function cardHtml(card) {
  return `<!doctype html><html><head><style>${fonts}
  body { background: var(--ink); color: var(--parchment); font-family: 'Geist'; position: relative; overflow: hidden; }
  body::before { content: ''; position: absolute; inset: 0; background:
    radial-gradient(1200px 700px at 85% 110%, rgba(30,59,214,.42), transparent 60%),
    radial-gradient(900px 500px at -10% -20%, rgba(30,59,214,.18), transparent 60%); }
  body::after { content: ''; position: absolute; inset: 0; opacity: .22;
    background-image: radial-gradient(rgba(242,232,213,.5) 1px, transparent 1.2px); background-size: 9px 9px;
    -webkit-mask-image: linear-gradient(115deg, transparent 45%, #000 100%); mask-image: linear-gradient(115deg, transparent 45%, #000 100%); }
  .wrap { position: absolute; left: 192px; right: 192px; top: 0; bottom: 0; display: flex; flex-direction: column; justify-content: center; z-index: 1; }
  .kicker { font: 500 22px/1 'Geist Mono'; letter-spacing: .14em; text-transform: uppercase; color: rgba(242,232,213,.62); display: flex; align-items: center; gap: 18px; }
  .kicker::before { content: ''; width: 44px; height: 2px; background: var(--ultramarine); box-shadow: 0 0 0 1px rgba(143,162,255,.25); }
  h1 { font: 400 ${card.size || 150}px/0.98 'Instrument Serif'; letter-spacing: -0.015em; margin-top: 34px; max-width: 18ch; text-wrap: balance; }
  h1 em { font-style: italic; color: #b9c4ff; }
  .lede { font: 400 36px/1.38 'Geist'; color: rgba(242,232,213,.86); margin-top: 40px; max-width: 34ch; text-wrap: pretty; }
  .rows { margin-top: 46px; display: grid; gap: 14px; }
  .row { font: 500 30px/1.3 'Geist'; color: rgba(242,232,213,.9); display: flex; gap: 22px; align-items: baseline; }
  .row b { font: 500 22px/1 'Geist Mono'; color: #8fa2ff; letter-spacing: .06em; min-width: 3ch; }
  .foot { position: absolute; left: 192px; right: 192px; top: 86px; display: flex; justify-content: space-between; font: 500 20px/1 'Geist Mono'; letter-spacing: .08em; color: rgba(242,232,213,.5); z-index: 1; }
  .note { position: absolute; left: 192px; right: 192px; bottom: 200px; font: 400 22px/1.4 'Geist'; color: rgba(242,232,213,.6); z-index: 1; }
  </style></head><body><div class="wrap">
  ${card.kicker ? `<div class="kicker">${esc(card.kicker)}</div>` : ''}
  <h1>${rich(card.title)}</h1>
  ${card.lede ? `<p class="lede">${rich(card.lede)}</p>` : ''}
  ${card.rows ? `<div class="rows">${card.rows.map(([k, v]) => `<div class="row"><b>${esc(k)}</b><span>${rich(v)}</span></div>`).join('')}</div>` : ''}
  </div>
  ${card.note ? `<div class="note">${esc(card.note)}</div>` : ''}
  ${card.foot ? `<div class="foot">${card.foot.map((f) => `<span>${esc(f)}</span>`).join('')}</div>` : ''}
  </body></html>`;
}

function captionHtml(text) {
  return `<!doctype html><html><head><style>${fonts}
  body { background: transparent; }
  .safe { position: absolute; left: 192px; right: 192px; bottom: 76px; display: flex; justify-content: center; }
  .pill { background: rgba(14,20,64,.94); color: var(--parchment); font: 500 38px/1.3 'Geist'; letter-spacing: -0.005em;
    padding: 18px 34px 19px; border-radius: 22px; max-width: 1420px; text-align: center; text-wrap: balance;
    box-shadow: 0 0 0 1px rgba(242,232,213,.10) inset, 0 12px 32px -10px rgba(14,20,64,.55), 0 2px 6px rgba(14,20,64,.25); }
  .pill b { font-weight: 600; color: #fff; }
  .pill code { font: 500 34px 'Geist Mono'; color: #b9c4ff; }
  </style></head><body><div class="safe"><div class="pill">${esc(text).replace(/\*\*(.+?)\*\*/g, '<b>$1</b>').replace(/`(.+?)`/g, '<code>$1</code>')}</div></div></body></html>`;
}

// A small speed tag, top right, for footage shown faster than real time.
function labelHtml(text) {
  return `<!doctype html><html><head><style>${fonts}
  body { background: transparent; }
  .tag { position: absolute; top: 64px; right: 96px; background: #1E3BD6; color: #fff; font: 500 30px/1 'Geist Mono';
    padding: 14px 20px; border-radius: 12px; letter-spacing: .02em; box-shadow: 0 10px 28px -10px rgba(14,20,64,.6); }
  </style></head><body><div class="tag">${esc(text)}</div></body></html>`;
}

const browser = await launch();
const page = await browser.newPage({ viewport: { width: 1920, height: 1080 } });
for (const card of edit.cards) {
  await page.setContent(cardHtml(card), { waitUntil: 'load' });
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: `${out}/card-${card.id}.png` });
}
const captions = typeof edit.captions === 'string' ? JSON.parse(readFileSync(root + edit.captions, 'utf8')) : edit.captions || edit.segments.flatMap((seg) => seg.captions || []);
let n = 0;
for (const cap of captions) {
  await page.setContent(captionHtml(cap.text), { waitUntil: 'load' });
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: `${out}/cap-${String(n++).padStart(3, '0')}.png`, omitBackground: true });
}
// A transparent frame for the gaps between captions.
await page.setContent('<html><body style="background:transparent"></body></html>');
await page.screenshot({ path: `${out}/cap-blank.png`, omitBackground: true });
for (const label of edit.labels || []) {
  await page.setContent(labelHtml(label.text), { waitUntil: 'load' });
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: `${out}/label-${label.id}.png`, omitBackground: true });
}
await browser.close();
console.log(`${edit.cards.length} cards, ${n} captions, ${(edit.labels || []).length} labels`);
