/**
 * Browser QA for the Expression Studio (spec 06). Uses the real page markup (emitted by the
 * studio page tests with UNTOLD_QA_HTML) and the real built stylesheet, in installed Microsoft Edge
 * through playwright-core. It does not sign in, so it checks structure, layout, focus, motion and
 * PNG rasterization, not data from the API.
 *
 * Usage: node qa/cards-qa.mjs [htmlDir] [outDir]
 */
import { mkdirSync, readdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { chromium } from "playwright-core";

const here = dirname(fileURLToPath(import.meta.url));
const htmlDir = resolve(process.argv[2] ?? join(here, "../qa-output/cards"));
const out = resolve(process.argv[3] ?? join(here, "../qa-output/cards-qa"));
const chunks = join(here, "../.next/static/chunks");
const css = readdirSync(chunks)
  .filter((f) => f.endsWith(".css"))
  .map((f) => join(chunks, f));
if (css.length === 0) throw new Error("Run `pnpm build` first: no stylesheet found.");
const snapshots = join(here, "../../../packages/card-renderer/src/__snapshots__");
mkdirSync(out, { recursive: true });

const viewports = [
  { name: "mobile-360", width: 360, height: 740 },
  { name: "tablet-768", width: 768, height: 1024 },
  { name: "desktop-1280", width: 1280, height: 800 },
];
const pages = ["gallery", "empty", "card"];
const report = { viewports: {}, failures: [], notes: [] };
const fail = (m) => report.failures.push(m);

function wrap(name) {
  const body = readFileSync(join(htmlDir, `${name}.html`), "utf8");
  const links = css.map((c) => `<link rel="stylesheet" href="${pathToFileURL(c).href}">`).join("");
  const file = join(out, `${name}.page.html`);
  writeFileSync(
    file,
    `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>${name}</title>${links}</head><body><main>${body}</main></body></html>`,
  );
  return pathToFileURL(file).href;
}

const browser = await chromium.launch({ channel: "msedge" });
report.browser = browser.version();

for (const vp of viewports) {
  report.viewports[vp.name] = {};
  for (const name of pages) {
    const context = await browser.newContext({ viewport: { width: vp.width, height: vp.height } });
    const page = await context.newPage();
    const problems = [];
    page.on("pageerror", (e) => problems.push(String(e)));
    await page.goto(wrap(name));
    const tag = `${vp.name}/${name}`;

    const layout = await page.evaluate(() => ({
      overflow: document.documentElement.scrollWidth - window.innerWidth,
      svgs: [...document.querySelectorAll("svg[role=img]")].map((s) => {
        const r = s.getBoundingClientRect();
        const [, , w, h] = s.getAttribute("viewBox").split(" ").map(Number);
        return {
          width: r.width,
          ratio: r.width / r.height / (w / h),
          named: !!s.querySelector("title") && !!s.querySelector("desc"),
        };
      }),
      h1: document.querySelectorAll("h1").length,
      lang: document.documentElement.lang,
    }));
    report.viewports[vp.name][name] = { overflow: layout.overflow, cards: layout.svgs.length };
    if (layout.overflow > 0) fail(`${tag}: horizontal overflow of ${layout.overflow}px`);
    if (layout.h1 !== 1) fail(`${tag}: expected one h1, found ${layout.h1}`);
    for (const s of layout.svgs) {
      if (s.width > vp.width) fail(`${tag}: a card is wider than the viewport`);
      if (Math.abs(s.ratio - 1) > 0.01) fail(`${tag}: a card lost its aspect ratio (${s.ratio})`);
      if (!s.named) fail(`${tag}: a card has no title and description`);
    }

    // Keyboard: every stop must show a focus ring, have a name and a target of at least 40px.
    const stops = [];
    for (let i = 0; i < 30; i++) {
      await page.keyboard.press("Tab");
      const info = await page.evaluate(() => {
        const focused = document.activeElement;
        if (!focused || focused === document.body) return null;
        // A visually hidden radio or checkbox shows focus on, and is named by, its label.
        const el =
          focused.tagName === "INPUT" && focused.closest("label")
            ? focused.closest("label")
            : focused;
        const cs = getComputedStyle(el);
        const r = el.getBoundingClientRect();
        return {
          tag: focused.tagName,
          name: (el.getAttribute("aria-label") || el.textContent || "").trim().slice(0, 40),
          outline: cs.outlineStyle !== "none" && parseFloat(cs.outlineWidth) >= 2,
          height: r.height,
          key: el.outerHTML.slice(0, 80),
        };
      });
      if (!info || stops.some((s) => s.key === info.key)) break;
      stops.push(info);
    }
    for (const s of stops) {
      if (!s.name) fail(`${tag}: focusable ${s.tag} has no name`);
      if (!s.outline) fail(`${tag}: no visible focus ring on "${s.name}"`);
      if (s.height < 40) fail(`${tag}: target "${s.name}" is only ${s.height}px high`);
    }
    report.viewports[vp.name][name].tabStops = stops.length;
    await page.screenshot({ path: join(out, `${tag.replace("/", "-")}.png`), fullPage: true });
    if (problems.length) fail(`${tag}: page errors ${problems.join("; ")}`);

    // Reduced motion: decorative animation must stop.
    if (name === "gallery" && vp.name === "desktop-1280") {
      const animated = () =>
        page.evaluate(() =>
          [...document.querySelectorAll(".untold-fog,.untold-rise")].map(
            (e) => getComputedStyle(e).animationName,
          ),
        );
      const normal = await animated();
      await page.emulateMedia({ reducedMotion: "reduce" });
      const reduced = await animated();
      report.notes.push(`animations normal=${normal.join(",")} reduced=${reduced.join(",")}`);
      if (!normal.length || normal.some((n) => n === "none"))
        fail("expected running animation without reduced motion");
      if (reduced.some((n) => n !== "none")) fail("animation still runs under reduced motion");
      const moves = await page.evaluate(() => {
        const el = document.querySelector("article a span");
        return el ? getComputedStyle(el).transitionProperty : "";
      });
      await page.emulateMedia({ reducedMotion: "reduce" });
      const reducedTransition = await page.evaluate(() => {
        const el = document.querySelector("article a span");
        return el ? getComputedStyle(el).transitionDuration : "";
      });
      report.notes.push(`hover transition normal=${moves} reduced-duration=${reducedTransition}`);
    }
    await context.close();
  }
}

// PNG rasterization in the browser, from the renderer's own SVG output.
const context = await browser.newContext();
const page = await context.newPage();
await page.goto("about:blank");
const files = readdirSync(snapshots).filter((f) => f.endsWith(".svg"));
const sizes = { portrait: [900, 1260], square: [1080, 1080], story: [1080, 1920] };
report.png = {};
for (const file of files) {
  const svg = readFileSync(join(snapshots, file), "utf8");
  const format = file.replace(".svg", "").split("-")[1];
  const [w, h] = sizes[format];
  const result = await page.evaluate(
    async ({ svg, w, h }) => {
      const sized = svg.replace("<svg ", `<svg width="${w}" height="${h}" `);
      const url = URL.createObjectURL(new Blob([sized], { type: "image/svg+xml;charset=utf-8" }));
      const img = new Image();
      await new Promise((res, rej) => {
        img.onload = res;
        img.onerror = () => rej(new Error("decode"));
        img.src = url;
      });
      const c = document.createElement("canvas");
      c.width = w;
      c.height = h;
      const ctx = c.getContext("2d");
      ctx.drawImage(img, 0, 0, w, h);
      const blob = await new Promise((r) => c.toBlob(r, "image/png"));
      const px = ctx.getImageData(0, 0, w, h).data;
      const seen = new Set();
      for (let i = 0; i < px.length; i += 4 * 997)
        seen.add((px[i] << 16) | (px[i + 1] << 8) | px[i + 2]);
      return { bytes: blob.size, colors: seen.size, type: blob.type };
    },
    { svg, w, h },
  );
  report.png[file] = result;
  if (result.type !== "image/png" || result.bytes < 20000 || result.colors < 30) {
    fail(`PNG of ${file} looks empty or broken: ${JSON.stringify(result)}`);
  }
}
await browser.close();
writeFileSync(join(out, "report.json"), JSON.stringify(report, null, 2));
console.log(
  JSON.stringify(
    {
      failures: report.failures,
      notes: report.notes,
      browser: report.browser,
      png: Object.keys(report.png).length,
    },
    null,
    2,
  ),
);
process.exit(report.failures.length ? 1 : 0);
