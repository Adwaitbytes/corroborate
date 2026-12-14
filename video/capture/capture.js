// Captures every real screen the film uses from the live site, at 1920x1080 CSS and DPR 2.
// Run through the Playwright MCP: browser_run_code_unsafe({ filename: "video/capture/capture.js" }).
// Writes assets/screens/<name>.png (3840x2160) and, via extract-boxes.sh, assets/screens/boxes.json (CSS-pixel boxes of
// every visible text leaf per shot, viewport coordinates), so scene files can frame real text.
async (page) => {
  const OUT = "/Users/adwaitkeshari/Desktop/hydra-db/video/assets/screens/";
  const SITE = "https://corroborate.vercel.app";
  const CLAIM = "Is total polyp detection higher, lower, or the same when comparing chromoscopy to conventional endoscopy?";
  const ABSTAIN = "Ivermectin lowers deaths from COVID-19 compared with placebo.";
  const ctx = await page.context().browser().newContext({ viewport: { width: 1920, height: 1080 }, deviceScaleFactor: 2, colorScheme: "light" });
  const p = await ctx.newPage();
  const boxes = {};
  const log = [];

  const leafBoxes = () =>
    p.evaluate(() =>
      [...document.querySelectorAll("body *")]
        .filter((e) => e.children.length === 0 && (e.innerText || "").trim().length > 0)
        .map((e) => {
          const b = e.getBoundingClientRect();
          return { t: e.innerText.replace(/\s+/g, " ").trim().slice(0, 120), box: [Math.round(b.x), Math.round(b.y), Math.round(b.width), Math.round(b.height)] };
        })
        .filter((x) => x.box[2] > 0 && x.box[3] > 0 && x.box[1] + x.box[3] > 0 && x.box[1] < 1080 && x.box[0] < 1920),
    );
  const shot = async (name, settle = 700) => {
    await p.waitForTimeout(settle);
    await p.screenshot({ path: OUT + name + ".png" });
    boxes[name] = { scrollY: await p.evaluate(() => scrollY), url: p.url(), text: await leafBoxes() };
    log.push(name);
  };
  const scrollTo = async (y) => {
    await p.evaluate((y) => window.scrollTo({ top: y, behavior: "instant" }), y);
  };
  // Scroll so a section's top sits just under the sticky header.
  const scrollToSection = async (labelledby, offset = 96) => {
    const y = await p.evaluate(
      ([id, off]) => {
        const s = document.querySelector(`section[aria-labelledby="${id}"]`);
        return s ? Math.max(0, s.getBoundingClientRect().top + scrollY - off) : null;
      },
      [labelledby, offset],
    );
    if (y === null) throw new Error("no section " + labelledby);
    await scrollTo(y);
  };
  const waitFor = (re, timeout = 90000) =>
    p.waitForFunction((src) => new RegExp(src, "i").test(document.querySelector("main")?.innerText || ""), re, { timeout });

  // Landing: hero, then the footer
  await p.goto(SITE + "/", { waitUntil: "load", timeout: 60000 });
  await shot("landing", 2500);
  const landingH = await p.evaluate(() => document.documentElement.scrollHeight);
  await p.screenshot({ path: OUT + "landing-full.png", fullPage: true });
  await scrollTo(landingH);
  await shot("landing-footer", 1200);

  // /check: idle, typing, typed, loading, result
  await p.goto(SITE + "/check", { waitUntil: "load", timeout: 60000 });
  await shot("check-idle", 1500);
  const ta = p.locator("textarea");
  await ta.click();
  await ta.pressSequentially(CLAIM.slice(0, 52), { delay: 4 });
  await shot("check-typing", 200);
  await ta.pressSequentially(CLAIM.slice(52), { delay: 4 });
  await shot("check-typed", 300);
  await p.getByRole("button", { name: /Check claim/ }).click();
  await shot("check-loading", 250);
  await shot("check-loading2", 900);
  await waitFor("HOW 16 STUDIES");
  await shot("check-result-top", 1800);
  await scrollToSection("verdict-heading");
  await shot("check-result");
  await scrollToSection("timeline-heading");
  await shot("check-timeline");
  // The graph path sits in the sticky left rail under the verdict, which scrolls on its own
  await p.locator('section[aria-labelledby="graph-heading"]').screenshot({ path: OUT + "check-graph-panel.png" });
  await p.evaluate(() => document.querySelector('section[aria-labelledby="graph-heading"]').scrollIntoView({ block: "center" }));
  await shot("check-graph", 900);
  await scrollToSection("evidence-heading");
  await shot("check-evidence");
  await p.screenshot({ path: OUT + "check-result-full.png", fullPage: true });

  // As of: drag the timeline cutoff back to 2005; later studies stay on the axis, hatched
  await scrollToSection("timeline-heading");
  await shot("asof-2026", 400);
  const slider = p.getByRole("slider").first();
  await slider.focus();
  for (let i = 0; i < 40; i++) {
    const v = Number(await slider.getAttribute("aria-valuenow"));
    if (v <= 2005) break;
    await p.keyboard.press("ArrowLeft");
    await p.waitForTimeout(50);
    const nv = Number(await slider.getAttribute("aria-valuenow"));
    if (nv === 2016 || nv === 2010) await shot("asof-" + nv + "-moving", 120);
  }
  await waitFor("Published by 31 Dec 2005");
  await shot("asof-2005", 1500);
  await scrollToSection("verdict-heading");
  await shot("asof-2005-verdict");
  await scrollToSection("evidence-heading");
  await shot("asof-2005-evidence");
  await scrollTo(0);
  await shot("asof-2005-top");

  // Abstention: a claim the graph holds no evidence for
  await p.goto(SITE + "/check", { waitUntil: "load", timeout: 60000 });
  await p.locator("textarea").click();
  await p.locator("textarea").pressSequentially(ABSTAIN, { delay: 4 });
  await shot("abstain-typed", 300);
  await p.getByRole("button", { name: /Check claim/ }).click();
  await shot("abstain-loading", 300);
  await waitFor("insufficient", 120000);
  await shot("abstain-result-top", 1800);
  await scrollToSection("verdict-heading");
  await shot("abstain-result");
  await p.screenshot({ path: OUT + "abstain-full.png", fullPage: true });

  // Benchmark, method, parity: top of page and each section, plus a full page for panning
  for (const route of ["benchmark", "method", "parity"]) {
    await p.goto(SITE + "/" + route, { waitUntil: "load", timeout: 60000 });
    await shot(route, 2500);
    await p.screenshot({ path: OUT + route + "-full.png", fullPage: true });
    const tops = await p.evaluate(() =>
      [...document.querySelectorAll("main section, main h2")].map((e) => Math.round(e.getBoundingClientRect().top + scrollY)).filter((y, i, a) => y > 700 && a.indexOf(y) === i),
    );
    let last = -9999;
    let n = 0;
    for (const y of tops.sort((a, b) => a - b)) {
      if (y - last < 700) continue;
      last = y;
      n += 1;
      await scrollTo(y - 96);
      await shot(`${route}-${n}`, 700);
    }
  }

  // The MCP sandbox has no fs: hand the boxes out through localStorage and storageState,
  // then `capture/extract-boxes.sh` turns that file into assets/screens/boxes.json.
  await p.goto(SITE + "/", { waitUntil: "domcontentloaded" });
  await p.evaluate((json) => localStorage.setItem("filmBoxes", json), JSON.stringify(boxes));
  await ctx.storageState({ path: OUT + ".boxes-storage.json" });
  await ctx.close();
  return { shots: log };
}
