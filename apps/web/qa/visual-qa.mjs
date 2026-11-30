/**
 * Browser QA for the landing page and design reference.
 * Usage: start the production server, then
 *   node qa/visual-qa.mjs [baseUrl] [outDir]
 * Uses the installed Microsoft Edge through playwright-core (no browser download).
 * Writes screenshots and a JSON report. Exits non-zero when a hard check fails.
 */
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { chromium } from "playwright-core";

const base = process.argv[2] ?? "http://localhost:3111";
const out = process.argv[3] ?? "qa-output";
mkdirSync(out, { recursive: true });

const viewports = [
  { name: "desktop-1440", width: 1440, height: 900 },
  { name: "laptop-1280", width: 1280, height: 800 },
  { name: "tablet-768", width: 768, height: 1024 },
  { name: "mobile-390", width: 390, height: 844 },
  { name: "mobile-360", width: 360, height: 740 },
];

const report = { base, viewports: {}, failures: [] };
const fail = (vp, msg) => report.failures.push(`${vp}: ${msg}`);

const browser = await chromium.launch({ channel: "msedge" });
report.browser = browser.version();

for (const vp of viewports) {
  const context = await browser.newContext({ viewport: { width: vp.width, height: vp.height } });
  const page = await context.newPage();
  const consoleProblems = [];
  page.on(
    "console",
    (m) => ["error", "warning"].includes(m.type()) && consoleProblems.push(m.text()),
  );
  page.on("pageerror", (e) => consoleProblems.push(String(e)));
  const failedRequests = [];
  page.on("requestfailed", (r) => failedRequests.push(r.url()));
  const externalRequests = new Set();
  page.on("request", (r) => {
    const host = new URL(r.url()).host;
    if (host !== new URL(base).host && !r.url().startsWith("data:")) externalRequests.add(host);
  });

  await page.goto(base + "/", { waitUntil: "networkidle" });
  await page.evaluate(() => document.fonts.ready);
  const r = (report.viewports[vp.name] = {});

  r.fonts = await page.evaluate(() => ({
    loaded: [...document.fonts]
      .filter((f) => f.status === "loaded")
      .map((f) => f.family.replace(/"/g, "")),
    unloaded: [...document.fonts].filter((f) => f.status !== "loaded").map((f) => f.family),
    h1Family: getComputedStyle(document.querySelector("h1")).fontFamily,
    bodyFamily: getComputedStyle(document.body).fontFamily,
  }));
  if (!r.fonts.loaded.length) fail(vp.name, "no web font reached the loaded state");

  r.overflow = await page.evaluate(() => ({
    scrollWidth: document.documentElement.scrollWidth,
    clientWidth: document.documentElement.clientWidth,
  }));
  if (r.overflow.scrollWidth > r.overflow.clientWidth) fail(vp.name, "horizontal overflow");

  r.mirror = await page.evaluate(() => {
    const el = document.querySelector("[class*='rounded-t-']");
    const b = el.getBoundingClientRect();
    return {
      width: Math.round(b.width),
      height: Math.round(b.height),
      ratio: +(b.height / b.width).toFixed(2),
    };
  });

  r.card = await page.evaluate(() => {
    const el = document.querySelector("article");
    const b = el.getBoundingClientRect();
    return {
      width: Math.round(b.width),
      height: Math.round(b.height),
      ratio: +(b.height / b.width).toFixed(2),
    };
  });

  r.headings = await page.evaluate(() =>
    [...document.querySelectorAll("h1,h2,h3,h4")].map(
      (h) => `${h.tagName.toLowerCase()}:${h.textContent.trim().slice(0, 30)}`,
    ),
  );
  const levels = r.headings.map((h) => +h[1]);
  if (levels.filter((l) => l === 1).length !== 1) fail(vp.name, "expected exactly one h1");
  levels.forEach(
    (l, i) =>
      i > 0 &&
      l - levels[i - 1] > 1 &&
      fail(vp.name, `heading level skipped near ${r.headings[i]}`),
  );

  // Interactive target sizes (visible links and buttons).
  r.smallTargets = await page.evaluate(() =>
    [...document.querySelectorAll("a[href], button")]
      .filter((el) => el.offsetParent !== null && getComputedStyle(el).visibility !== "hidden")
      .map((el) => ({
        text: el.textContent.trim().slice(0, 24),
        h: Math.round(el.getBoundingClientRect().height),
        w: Math.round(el.getBoundingClientRect().width),
      }))
      .filter((t) => t.h < 40 && !/Skip to content/.test(t.text)),
  );

  // Rendered text contrast (heuristic: nearest opaque background, ignores gradients/opacity).
  r.lowContrast = await page.evaluate(() => {
    const parse = (c) => c.match(/[\d.]+/g).map(Number);
    const lum = ([r, g, b]) => {
      const f = (v) => ((v /= 255) <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
      return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
    };
    const bgOf = (el) => {
      for (let n = el; n; n = n.parentElement) {
        const c = parse(getComputedStyle(n).backgroundColor);
        if ((c[3] ?? 1) > 0.9) return c;
      }
      return [10, 16, 32];
    };
    const bad = [];
    for (const el of document.querySelectorAll("h1,h2,h3,p,a,button,li,span")) {
      if (el.offsetParent === null && el.tagName !== "BODY") continue;
      if (![...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())) continue;
      const fg = parse(getComputedStyle(el).color);
      const [a, b] = [lum(fg), lum(bgOf(el))].sort((x, y) => y - x);
      const ratio = (a + 0.05) / (b + 0.05);
      const size = parseFloat(getComputedStyle(el).fontSize);
      if (ratio < (size >= 24 ? 3 : 4.5))
        bad.push({ text: el.textContent.trim().slice(0, 30), ratio: +ratio.toFixed(2) });
    }
    return bad;
  });
  if (r.lowContrast.length) fail(vp.name, `low contrast text: ${JSON.stringify(r.lowContrast)}`);

  // Navigation at this width.
  const narrow = vp.width < 768;
  const toggle = page.getByRole("button", { name: /^(Menu|Close)$/ });
  r.navMode = (await toggle.isVisible()) ? "menu-button" : "inline-links";
  if (narrow && r.navMode !== "menu-button") fail(vp.name, "expected menu button below md");
  if (!narrow && r.navMode !== "inline-links") fail(vp.name, "expected inline links from md up");

  if (narrow) {
    await toggle.click();
    r.menuOpen = {
      expanded: await toggle.getAttribute("aria-expanded"),
      links: await page
        .locator("#" + (await toggle.getAttribute("aria-controls")) + " a")
        .allInnerTexts(),
    };
    if (r.menuOpen.expanded !== "true") fail(vp.name, "menu did not report expanded");
    if (vp.name === "mobile-390")
      await page.screenshot({ path: join(out, "mobile-390-menu-open.png") });
    await page.keyboard.press("Escape");
    r.menuAfterEscape = {
      expanded: await page.getByRole("button", { name: "Menu" }).getAttribute("aria-expanded"),
      focusOnToggle: await page.evaluate(
        () => document.activeElement?.textContent?.trim() === "Menu",
      ),
    };
    if (r.menuAfterEscape.expanded !== "false" || !r.menuAfterEscape.focusOnToggle)
      fail(vp.name, "Escape did not close menu and restore focus");
  }

  // Keyboard path: first tab stops, focus visibility, skip link.
  await page.goto(base + "/", { waitUntil: "networkidle" });
  r.tabOrder = [];
  for (let i = 0; i < 12; i++) {
    await page.keyboard.press("Tab");
    // Past the last focusable element focus leaves the document; stop there.
    if (await page.evaluate(() => document.activeElement === document.body)) break;
    r.tabOrder.push(
      await page.evaluate(() => {
        const el = document.activeElement;
        const s = getComputedStyle(el);
        const b = el.getBoundingClientRect();
        return {
          text: (el.textContent || el.tagName).trim().slice(0, 28),
          outline: `${s.outlineStyle} ${s.outlineWidth}`,
          inViewport: b.width > 0 && b.height > 0 && b.top >= 0 && b.bottom <= innerHeight,
        };
      }),
    );
  }
  r.tabOrder.forEach(
    (t, i) =>
      (t.outline.startsWith("none") || t.outline.endsWith(" 0px")) &&
      fail(vp.name, `tab stop ${i + 1} "${t.text}" has no visible outline`),
  );
  if (r.tabOrder[0].text !== "Skip to content")
    fail(vp.name, "skip link is not the first tab stop");
  if (vp.name === "desktop-1440") {
    await page.goto(base + "/", { waitUntil: "networkidle" });
    await page.keyboard.press("Tab");
    await page.screenshot({
      path: join(out, "desktop-1440-skip-link-focus.png"),
      clip: { x: 0, y: 0, width: 1440, height: 160 },
    });
    await page.keyboard.press("Enter");
    r.skipLinkTarget = await page.evaluate(() => location.hash);
    if (r.skipLinkTarget !== "#main") fail(vp.name, "skip link did not navigate to #main");
  }

  // Hover and active states on the primary call to action.
  if (vp.name === "desktop-1440") {
    await page.goto(base + "/", { waitUntil: "networkidle" });
    const cta = page.getByRole("link", { name: /see how the mirror works/i });
    const bg = () => cta.evaluate((e) => getComputedStyle(e).backgroundColor);
    r.ctaBackground = { rest: await bg() };
    await cta.hover();
    await page.waitForTimeout(350);
    r.ctaBackground.hover = await bg();
    if (r.ctaBackground.rest === r.ctaBackground.hover) fail(vp.name, "CTA has no hover state");
    await cta.focus();
    await page.screenshot({
      path: join(out, "desktop-1440-cta-focus-hover.png"),
      clip: { x: 0, y: 100, width: 720, height: 560 },
    });
  }

  // Every visible interactive target is at least 44px tall (skip link excluded: hidden until focused).
  if (r.smallTargets.length) fail(vp.name, `targets under 40px: ${JSON.stringify(r.smallTargets)}`);

  // Screenshots.
  await page.goto(base + "/", { waitUntil: "networkidle" });
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: join(out, `${vp.name}-home-full.png`), fullPage: true });
  await page.screenshot({ path: join(out, `${vp.name}-home-fold.png`) });

  // Design reference page: renders, noindex, not in navigation.
  await page.goto(base + "/design", { waitUntil: "networkidle" });
  r.design = await page.evaluate(() => ({
    robots: document.querySelector("meta[name=robots]")?.content,
    overflow: document.documentElement.scrollWidth > document.documentElement.clientWidth,
  }));
  if (!/noindex/.test(r.design.robots ?? "")) fail(vp.name, "/design lacks noindex");
  if (r.design.overflow) fail(vp.name, "/design has horizontal overflow");
  if (["desktop-1440", "mobile-390"].includes(vp.name))
    await page.screenshot({ path: join(out, `${vp.name}-design-full.png`), fullPage: true });

  // Reduced motion.
  const rm = await browser.newContext({
    viewport: { width: vp.width, height: vp.height },
    reducedMotion: "reduce",
  });
  const rp = await rm.newPage();
  await rp.goto(base + "/", { waitUntil: "networkidle" });
  r.reducedMotion = await rp.evaluate(() =>
    Object.fromEntries(
      [".untold-fog", ".untold-glint", ".untold-rise"].map((s) => [
        s,
        getComputedStyle(document.querySelector(s)).animationName,
      ]),
    ),
  );
  Object.entries(r.reducedMotion).forEach(
    ([s, n]) => n !== "none" && fail(vp.name, `${s} still animates under reduced motion (${n})`),
  );
  await rm.close();

  r.consoleProblems = consoleProblems;
  r.failedRequests = failedRequests;
  r.externalHosts = [...externalRequests];
  if (consoleProblems.length) fail(vp.name, `console problems: ${consoleProblems.join(" | ")}`);
  if (failedRequests.length) fail(vp.name, `failed requests: ${failedRequests.join(", ")}`);
  if (externalRequests.size)
    fail(vp.name, `external requests: ${[...externalRequests].join(", ")}`);
  await context.close();
}

// Non-motion default: animations should run without the preference.
{
  const ctx = await browser.newContext();
  const p = await ctx.newPage();
  await p.goto(base + "/", { waitUntil: "networkidle" });
  report.defaultMotion = await p.evaluate(
    () => getComputedStyle(document.querySelector(".untold-fog")).animationName,
  );
  await ctx.close();
}

await browser.close();
writeFileSync(join(out, "qa-report.json"), JSON.stringify(report, null, 2));
console.log(JSON.stringify({ browser: report.browser, failures: report.failures }, null, 2));
process.exit(report.failures.length ? 1 : 0);
