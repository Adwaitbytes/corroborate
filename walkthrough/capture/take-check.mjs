// Take 1, the product: a benchmark claim on /check, its verdict, graph path, quotes, timeline, two as-of
// dates, then a claim the corpus cannot answer.
import { startTake } from './rec.mjs';

const MINOXIDIL = 'Is the rate of hair regrowth higher, lower, or the same when comparing minoxidil to placebo?';

const t = await startTake('check');
const { page } = t;
const apiCall = () => page.waitForResponse((r) => r.url().includes('/api/check') && r.request().method() === 'POST', { timeout: 150000 });

await t.goto('https://corroborate.vercel.app/check');
await t.begin();
t.mark('open');
await t.sleep(3200);
await t.scrollTo(page.locator('textarea'), { offset: 120 });
await t.sleep(600);

const chip = page.getByRole('button', { name: /Ultrasound · dense breasts/ });
t.mark('chip');
await t.hover(chip, 900);
await t.sleep(900);
let response = apiCall();
await t.click(chip, { ms: 300 });
await response;
await page.locator('#verdict-heading').waitFor();
await t.sleep(1400);

const verdictCard = page.locator('section', { has: page.locator('#verdict-heading') });
await t.scrollTo(verdictCard, { offset: 40 });
t.mark('verdict');
await t.zoomTo(page.locator('#verdict-heading'), 1.55, { anchorY: 0.42 });
await t.sleep(4200);
await t.zoomOut();

const timeline = page.locator('section', { has: page.locator('#timeline-heading') });
t.mark('timeline');
await t.zoomTo(timeline, 1.45);
await t.sleep(4800);
await t.zoomOut();

const firstStudy = page.locator('li[id^="study-"]').first();
await t.scrollTo(firstStudy, { offset: 140 });
t.mark('quote');
await t.zoomTo(firstStudy, 1.6);
await t.sleep(5200);
await t.zoomOut();

// Each cited study carries its graph path: intervention -> comparator -> outcome.
const pathStudy = page.locator('#study-34406400');
await t.scrollTo(pathStudy, { offset: 160 });
t.mark('graph');
await t.zoomTo(pathStudy, 1.5);
await t.hover(pathStudy.getByText(/Mammography with adjunct/), 900);
await t.sleep(4600);
await t.zoomOut();

// As of the end of 2020: the 2021 study falls outside the cutoff.
const dateInput = page.locator('input[type=date]');
const submit = page.getByRole('button', { name: /Check claim/ });
await t.scrollTo(page.locator('textarea'), { offset: 120 });
t.mark('asof2020');
await t.clickDay(dateInput, 700);
await t.type('31122020', 110);
await t.sleep(700);
response = apiCall();
await t.click(submit);
await response;
await t.sleep(1600);
await t.scrollTo(verdictCard, { offset: 40 });
t.mark('asof2020-result');
await t.sleep(1800);
await t.zoomTo(timeline, 1.45);
await t.sleep(4800);
await t.zoomOut();

// As of the end of 2011: nothing had been published, so the checker abstains without calling a model.
await t.scrollTo(page.locator('textarea'), { offset: 120 });
t.mark('asof2011');
await t.clickDay(dateInput, 600);
await t.type('31122011', 110);
await t.sleep(600);
response = apiCall();
await t.click(submit);
await response;
await t.sleep(1600);
await t.scrollTo(verdictCard, { offset: 40 });
t.mark('asof2011-result');
await t.zoomTo(page.locator('#verdict-heading'), 1.5, { anchorY: 0.42 });
await t.sleep(5200);
await t.zoomOut();

// A claim the corpus cannot answer.
await t.scrollTo(page.locator('textarea'), { offset: 120 });
t.mark('abstain');
await dateInput.fill('');
await t.click(page.locator('textarea'), { ms: 600 });
await page.keyboard.press('ControlOrMeta+A');
await page.keyboard.press('Backspace');
await t.type(MINOXIDIL, 26);
await t.sleep(700);
response = apiCall();
await t.click(submit);
await response;
await t.sleep(1600);
await t.scrollTo(verdictCard, { offset: 40 });
t.mark('abstain-result');
await t.zoomTo(page.locator('#verdict-heading'), 1.5, { anchorY: 0.42 });
await t.sleep(4200);
await t.zoomOut();
const evidence = page.locator('#evidence-heading');
if (await evidence.count()) {
  await t.scrollTo(evidence, { offset: 200 });
  t.mark('abstain-evidence');
  await t.zoomTo(evidence, 1.5);
  await t.sleep(4000);
  await t.zoomOut();
}
await t.end();
