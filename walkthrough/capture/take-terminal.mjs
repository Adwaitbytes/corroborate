// The `make verify` take: a real recorded run (assets/make-verify.cast) replayed at its own timing in xterm.js.
import { readFileSync } from 'node:fs';
import { startTake } from './rec.mjs';

const cast = readFileSync(new URL('../assets/make-verify.cast', import.meta.url), 'utf8');
const t = await startTake('terminal');
await t.goto(new URL('./terminal.html', import.meta.url).href, { settle: 600 });
await t.page.evaluate(() => window.ready);
await t.begin();
t.mark('open');
await t.page.evaluate((c) => window.play(c), cast);
t.mark('pass');
await t.sleep(3500);
await t.end();
