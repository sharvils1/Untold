import { expect, test, type Page } from "@playwright/test";
import { mkdirSync } from "node:fs";
import { resolve } from "node:path";

/**
 * Real-browser QA of public identity profiles (spec 09). Microsoft Edge, the real Next.js
 * production build, the real UNTOLD API and a throwaway PostgreSQL, signed in through the Supabase
 * Auth test double. The visitor is a second, signed-out browser context.
 *
 * THE AI PROVIDER AND THE IMAGE STORE ARE FAKES (tests/aiutil.py). The avatar is a generated
 * gradient. Nothing here calls OpenAI or Supabase Storage.
 */
const PASSWORD = "correct-horse-1";
const API = "http://127.0.0.1:8010";
const SHOTS = resolve(__dirname, "../../docs/kiro-usage/screenshots/spec-09-qa");
const WIDTHS = [360, 768, 1280] as const;
mkdirSync(SHOTS, { recursive: true });
test.use({ actionTimeout: 15_000 });

const email = () => `pub${Date.now()}@example.test`;

async function steer(body: { text?: string; image?: string; delay?: number }) {
  const r = await fetch(`${API}/_t/ai`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  expect(r.ok).toBeTruthy();
}

async function signUpAndSeed(page: Page) {
  await page.goto("/sign-up");
  await page.getByLabel("Email").fill(email());
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page).toHaveURL(/\/app\/onboarding$/);
  await page.getByLabel("Display name").fill("Mira Moon");
  for (let i = 0; i < 3; i++) await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("button", { name: "Save and continue" }).click();
  await expect(page).toHaveURL(/\/app\/summon$/);
  await page.goto("/app/identity");
  const form = page.getByRole("form", { name: "Write your own" });
  for (const [label, value] of [
    ["Night walks", "Walks at night to think."],
    ["Old maps", "Collects old maps."],
    ["Folk tales", "Likes reading folk tales."],
  ] as const) {
    await form.getByLabel("Label").fill(label);
    await form.getByLabel("Description").fill(value);
    await form.getByRole("button", { name: "Add to my identity" }).click();
    await expect(page.getByRole("heading", { name: label, level: 3 })).toBeVisible();
  }
}

async function makePublic(page: Page, label: string) {
  await page.goto("/app/identity");
  await page.getByRole("link", { name: new RegExp(label) }).first().click();
  await page.getByRole("button", { name: "Make public…" }).click();
  await page.getByRole("button", { name: `Yes, make “${label}” public` }).click();
  await expect(page.getByText("This is eligible for your public profile.")).toBeVisible();
}

/** Layout and control checks at the current viewport. */
async function check(page: Page, where: string) {
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  );
  expect(overflow, `${where}: horizontal overflow`).toBeLessThanOrEqual(0);
  const problems = await page.evaluate(() => {
    const out: string[] = [];
    const sel = "button, a[href], select, textarea, input:not([type=checkbox]):not([type=radio])";
    for (const el of document.querySelectorAll<HTMLElement>(sel)) {
      const r = el.getBoundingClientRect();
      if (r.width === 0 || r.height === 0 || getComputedStyle(el).visibility === "hidden") continue;
      if (el.closest("#__next-route-announcer__") || el.className?.toString().includes("sr-only")) continue;
      const name =
        el.getAttribute("aria-label") ||
        el.textContent?.trim() ||
        (el as HTMLInputElement).labels?.[0]?.textContent?.trim();
      if (!name) out.push(`no name: <${el.tagName.toLowerCase()}>`);
      if (r.height < 40 && !(el.tagName === "A" && el.closest("p, li") && r.height >= 20))
        out.push(`small target ${Math.round(r.height)}px: ${name?.slice(0, 40)}`);
    }
    return out;
  });
  expect(problems, `${where}: controls`).toEqual([]);
  const structure = await page.evaluate(() => ({
    h1: document.querySelectorAll("h1").length,
    main: document.querySelectorAll("main, [role=main]").length,
    lang: document.documentElement.lang,
    imagesWithoutAlt: [...document.querySelectorAll("img")].filter((i) => !i.hasAttribute("alt")).length,
  }));
  expect(structure.h1, `${where}: one h1`).toBe(1);
  expect(structure.main, `${where}: one main landmark`).toBe(1);
  expect(structure.lang).toBe("en");
  expect(structure.imagesWithoutAlt).toBe(0);
}

async function atEveryWidth(page: Page, name: string) {
  for (const w of WIDTHS) {
    await page.setViewportSize({ width: w, height: w === 360 ? 780 : w === 768 ? 1024 : 900 });
    await page.waitForTimeout(150);
    await check(page, `${name} @${w}`);
    await page.screenshot({ path: `${SHOTS}/${name}-${w}.png`, fullPage: true });
  }
  await page.setViewportSize({ width: 1280, height: 900 });
}

test("publish, view as a visitor, change visibility, unpublish (fake provider)", async ({
  page,
  browser,
}) => {
  test.setTimeout(300_000);
  await page.setViewportSize({ width: 1280, height: 900 });
  await steer({ text: "ok", image: "ok", delay: 0 });
  await signUpAndSeed(page);
  for (const label of ["Night walks", "Old maps", "Folk tales"]) await makePublic(page, label);

  await page.goto("/app/studio");
  await page.getByRole("button", { name: "Conjure cards" }).click();
  await expect(page.getByRole("link", { name: /^Open the card/ }).first()).toBeVisible();

  await page.goto("/app/studio/avatars");
  await page.getByLabel("Archetype", { exact: true }).selectOption("seer");
  await page.getByRole("button", { name: "Show what will be sent" }).click();
  await page.getByRole("button", { name: "Make my avatar" }).click();
  await expect(page.getByRole("img", { name: /Avatar: seer/ })).toBeVisible({ timeout: 30_000 });

  // ---- publish studio -----------------------------------------------------------------------
  await page.goto("/app/publish");
  await expect(page.getByRole("heading", { level: 1, name: "Publish a public page" })).toBeVisible();
  await atEveryWidth(page, "publish-start");
  await page.getByLabel("Your public address").fill("mira_moon");
  await page.getByRole("button", { name: "Claim this handle" }).click();
  await expect(page.getByText("Nothing is public yet.")).toBeVisible();
  // Private by default: nothing is ticked, and a signed-out visitor sees nothing yet.
  for (const box of await page.getByRole("checkbox").all()) await expect(box).not.toBeChecked();
  const visitor = await browser.newContext({ viewport: { width: 1280, height: 900 } });
  const guest = await visitor.newPage();
  expect((await guest.goto("/u/mira_moon"))?.status()).toBe(404);

  await page.getByLabel(/Show my display name/).check();
  await page.getByLabel(/Show my introduction/).isDisabled();
  await page.getByRole("checkbox", { name: /& 1 more/ }).check();
  await page.getByRole("radio", { name: /Portrait 1/ }).check();
  await page.getByRole("button", { name: "Preview what visitors will see" }).click();
  await expect(page.getByRole("heading", { name: "Preview" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Publish", exact: true })).toBeDisabled();
  await atEveryWidth(page, "publish-preview");
  await page.getByLabel(/publish exactly this/i).check();
  await page.getByRole("button", { name: "Publish", exact: true }).click();
  await expect(page.getByText("Your page is public.")).toBeVisible();
  await atEveryWidth(page, "publish-done");

  // ---- the visitor ---------------------------------------------------------------------------
  const go = await guest.goto("/u/mira_moon");
  expect(go?.status()).toBe(200);
  await expect(guest.getByRole("heading", { level: 1, name: "Mira Moon" })).toBeVisible();
  await expect(guest.locator("p").getByText("@mira_moon", { exact: true })).toBeVisible();
  await expect(guest.getByText("Old maps", { exact: true })).toBeVisible();
  await expect(guest.locator("svg[role=img]").first()).toBeVisible();
  const avatar = guest.getByRole("img", { name: /Portrait chosen by Mira Moon/ });
  await expect(avatar).toBeVisible();
  await expect
    .poll(() => avatar.evaluate((el: HTMLImageElement) => el.complete && el.naturalWidth))
    .toBeGreaterThan(50);
  expect(await guest.locator('meta[name="robots"]').getAttribute("content")).toContain("noindex");
  expect(await guest.title()).toContain("Mira Moon");
  await expect(guest.getByRole("button")).toHaveCount(0); // no private controls for visitors
  await expect(guest.getByRole("link", { name: "Publish" })).toHaveCount(0);
  const body = await guest.content();
  expect(body).not.toMatch(/Private identity card|attribute_id|user_id|evidence/i);
  for (const w of WIDTHS) {
    await guest.setViewportSize({ width: w, height: w === 360 ? 780 : w === 768 ? 1024 : 900 });
    await guest.waitForTimeout(150);
    await check(guest, `public @${w}`);
    await guest.screenshot({ path: `${SHOTS}/public-profile-${w}.png`, fullPage: true });
  }
  // Keyboard: the page is reachable and shows a focus ring.
  await guest.keyboard.press("Tab");
  await guest.keyboard.press("Tab");
  const ring = await guest.evaluate(() => {
    const s = getComputedStyle(document.activeElement as Element);
    return s.outlineStyle !== "none" || s.boxShadow !== "none";
  });
  expect(ring).toBeTruthy();
  const avatarFetch = await fetch("http://127.0.0.1:3010/u/mira_moon/avatar");
  expect(avatarFetch.status).toBe(200);
  expect(avatarFetch.headers.get("cache-control")).toBe("no-cache");

  // ---- visibility downgrade takes effect on the next request ---------------------------------
  await page.goto("/app/identity");
  await page.getByRole("link", { name: /Old maps/ }).first().click();
  await page.getByRole("button", { name: "Make private" }).click();
  await expect(page.getByRole("button", { name: "Make public…" })).toBeVisible();
  await guest.setViewportSize({ width: 1280, height: 900 });
  await guest.reload();
  await expect(guest.getByText("Old maps", { exact: true })).toHaveCount(0);
  await expect(guest.locator("svg[role=img]")).toHaveCount(0); // its card hid whole
  await expect(guest.getByRole("heading", { level: 1, name: "Mira Moon" })).toBeVisible();

  // ---- unpublish -----------------------------------------------------------------------------
  await page.goto("/app/publish");
  await page.getByRole("button", { name: "Unpublish now" }).click();
  await expect(page.getByText(/no longer public/)).toBeVisible();
  expect((await guest.goto("/u/mira_moon"))?.status()).toBe(404);
  await expect(guest.getByRole("heading", { name: "This reflection does not exist" })).toBeVisible();
  await guest.screenshot({ path: `${SHOTS}/public-404-1280.png`, fullPage: true });
  expect((await fetch("http://127.0.0.1:3010/u/mira_moon/avatar")).status).toBe(404);
  await visitor.close();
});
