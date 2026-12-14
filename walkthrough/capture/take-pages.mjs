// Takes 2+: the evidence pages, live. Usage: node capture/take-pages.mjs <take> [...takes]
import { startTake } from './rec.mjs';

const SITE = 'https://corroborate.vercel.app';
const REPO = 'https://github.com/Adwaitbytes/corroborate';

const mdHeading = (page, level, text) => page.locator(`.markdown-body h${level}`, { hasText: text }).first();

const takes = {
  async benchmark(t) {
    const { page } = t;
    await t.goto(`${SITE}/benchmark`);
    await t.begin();
    t.mark('open');
    await t.sleep(2600);
    const verdict = page.locator('section, article, div', { has: page.getByRole('heading', { name: 'Not supported' }) }).last();
    await t.scrollTo(page.getByRole('heading', { name: 'Not supported' }), { offset: 200 });
    t.mark('primary');
    await t.zoomTo(verdict, 1.3);
    await t.sleep(6500);
    await t.zoomOut();
    const plot = page.locator('figure', { hasText: 'Accuracy difference of each arm' });
    await t.scrollTo(page.getByRole('heading', { name: /Difference in accuracy versus/ }), { offset: 60 });
    t.mark('ci-plot');
    await t.hover(plot, 900);
    await t.sleep(6000);
    const table = page.locator('table').first();
    await t.scrollTo(page.getByRole('heading', { name: /Accuracy, recall, cost and speed/ }), { offset: 60 });
    t.mark('arms-table');
    await t.zoomTo(table, 1.3, { anchorY: 0.62 });
    await t.sleep(6000);
    await t.zoomOut();
  },

  async readme(t) {
    const { page } = t;
    await t.goto(`${REPO}`, { cssZoom: 1.5 });
    await t.begin();
    t.mark('open');
    await t.sleep(2200);
    const judge = mdHeading(page, 2, 'Judge it in 90 seconds');
    await t.scrollTo(judge, { offset: 40 });
    t.mark('judge');
    await t.sleep(7500);
    const headline = mdHeading(page, 2, 'Headline result, honestly');
    await t.scrollTo(headline, { offset: 40 });
    t.mark('headline');
    await t.sleep(7000);
  },

  async prereg(t) {
    const { page } = t;
    await t.goto(`${REPO}/blob/main/PREREGISTRATION.md`, { cssZoom: 1.5 });
    await t.scrollTo(mdHeading(page, 1, 'Preregistration'), { offset: 60, ms: 10 });
    await t.begin();
    t.mark('open');
    await t.sleep(5500);
    const hyp = mdHeading(page, 2, 'Hypotheses');
    await t.scrollTo(hyp, { offset: 60 });
    t.mark('hypotheses');
    await t.sleep(5500);
  },

  async analysis(t) {
    const { page } = t;
    await t.goto(`${REPO}/blob/main/results/ANALYSIS.md`, { cssZoom: 1.5 });
    await t.scrollTo(mdHeading(page, 1, 'Analysis'), { offset: 60, ms: 10 });
    await t.begin();
    t.mark('open');
    await t.sleep(1200);
    const headroom = mdHeading(page, 2, '1. Retrieval headroom');
    await t.scrollTo(headroom, { offset: 60 });
    t.mark('headroom');
    await t.sleep(5000);
    const taxonomy = mdHeading(page, 2, '2. Where the primary system');
    await t.scrollTo(taxonomy, { offset: 60 });
    t.mark('taxonomy');
    await t.sleep(5500);
    const tally = mdHeading(page, 2, '3. The aggregation tally');
    await t.scrollTo(tally, { offset: 60 });
    t.mark('tally');
    await t.sleep(5000);
    const ablations = mdHeading(page, 2, '7. Ablations');
    await t.scrollTo(ablations, { offset: 60 });
    t.mark('ablations');
    await t.sleep(6000);
  },

  async audit(t) {
    const { page } = t;
    await t.goto(`${REPO}/blob/main/results/AUDIT.md`, { cssZoom: 1.5 });
    await t.scrollTo(mdHeading(page, 2, 'Temporal correctness'), { offset: 60, ms: 10 });
    await t.begin();
    t.mark('asof');
    await t.sleep(1500);
    await t.scrollTo(page.locator('.markdown-body table').first(), { offset: 140 });
    t.mark('table');
    await t.sleep(4000);
    const prov = mdHeading(page, 2, 'Provenance');
    await t.scrollTo(prov, { offset: 60 });
    t.mark('provenance');
    await t.sleep(4500);
  },

  async parity(t) {
    const { page } = t;
    await t.goto(`${SITE}/parity`);
    await t.begin();
    t.mark('open');
    await t.sleep(2800);
    const match = page.getByRole('heading', { name: 'No mismatches' });
    await t.scrollTo(match, { offset: 220 });
    t.mark('parity');
    await t.zoomTo(page.locator('section, div', { has: match }).last(), 1.25);
    await t.sleep(5500);
    await t.zoomOut();
    const runs = page.getByRole('heading', { name: /Two runs, reported as they happened/ });
    await t.scrollTo(runs, { offset: 60 });
    t.mark('loadtest');
    await t.sleep(1000);
    await t.zoomTo(page.locator('section', { has: runs }).last(), 1.2, { anchorY: 0.5 });
    await t.sleep(7500);
    await t.zoomOut();
  },

  async hf(t) {
    const { page } = t;
    await t.goto('https://huggingface.co/datasets/Adwaitkeshari/corroborate-eval-cache', { settle: 3000, cssZoom: 1.6 });
    await t.begin();
    t.mark('open');
    await t.sleep(3000);
    await t.scrollTo(400);
    t.mark('card');
    await t.sleep(4500);
    const files = page.getByRole('link', { name: /Files and versions/ }).first();
    if (await files.count()) {
      await t.click(files, { ms: 800 });
      await page.waitForLoadState('load');
      await t.sleep(1500);
      t.mark('files');
      await t.sleep(4500);
    }
  },

  async prs(t) {
    const { page } = t;
    for (const [n, label] of [[1623, 'pr-a'], [1624, 'pr-b']]) {
      await t.goto(`https://github.com/hydra-db/selfgraph/pull/${n}`, { settle: 2200, cssZoom: 1.5 });
      if (n === 1623) await t.begin();
      t.mark(label);
      await t.sleep(1800);
      const title = page.locator('.gh-header-title, h1').first();
      await t.sleep(3500);
      await t.scrollTo(380);
      t.mark(`${label}-body`);
      await t.sleep(5200);
    }
  },

  async gtm(t) {
    const { page } = t;
    const live = (await fetch(`${SITE}/for-teams`)).status === 200;
    if (live) {
      await t.goto(`${SITE}/for-teams`);
      await t.begin();
      t.mark('open-live');
      await t.sleep(3000);
      const h = (name) => page.getByRole('heading', { name }).first();
      for (const [label, heading, zoomOn, z, hold] of [
        ['buyer', /Medical reviewers, and the agencies/, /Pharma promotional review/, 1.35, 6500],
        ['job', /Every claim needs a reference/, null, 0, 5500],
        ['trust', /Built to be checked, not believed/, null, 0, 5000],
        ['pricing', /^Proposed pricing$/, /^Proposed pricing$/, 1.3, 6500],
        ['plan', /Milestones with a pass line/, /^Discovery$/, 1.3, 7000],
      ]) {
        await t.scrollTo(h(heading), { offset: 80 });
        t.mark(label);
        if (zoomOn) {
          await t.zoomTo(page.locator('section', { has: h(zoomOn) }).last(), z, { anchorY: 0.5 });
          await t.sleep(hold);
          await t.zoomOut();
        } else {
          await t.sleep(hold);
        }
      }
      return;
    }
    await t.goto(`${REPO}/blob/main/docs/GTM.md`);
    await t.scrollTo(mdHeading(page, 1, 'go-to-market'), { offset: 60, ms: 10 });
    await t.begin();
    t.mark('open-doc');
    await t.sleep(3500);
    for (const [label, level, text] of [
      ['buyer', 3, 'Primary: pharma promotional review'],
      ['pricing', 2, '8. Pricing and unit economics'],
      ['plan', 2, '12. 90-day plan'],
    ]) {
      const h = mdHeading(page, level, text);
      await t.scrollTo(h, { offset: 60 });
      t.mark(label);
      await t.zoomTo(h, 1.3, { anchorY: 0.15 });
      await t.sleep(6000);
      await t.zoomOut();
    }
  },
};

for (const name of process.argv.slice(2)) {
  const t = await startTake(name);
  await takes[name](t);
  await t.end();
}
