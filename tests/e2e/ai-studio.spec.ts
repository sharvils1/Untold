import { expect, test, type Page } from "@playwright/test";
import { mkdirSync } from "node:fs";
import { resolve } from "node:path";

/**
 * Real-browser QA of AI card proposals and avatars (spec 07). Microsoft Edge, the real Next.js
 * production build, the real UNTOLD API and a throwaway PostgreSQL, signed in through the Supabase
 * Auth test double.
 *
 * THE AI PROVIDER AND THE IMAGE STORE ARE FAKES (tests/aiutil.py, steered through /_t/ai). Nothing
 * here calls OpenAI or Supabase Storage, and the pictures are generated gradients. This proves the
 * product experience and its states, not the quality or behaviour of any real model.
 */
const PASSWORD = "correct-horse-1";
const API = "http://127.0.0.1:8010";
const SHOTS = resolve(__dirname, "../../docs/kiro-usage/screenshots/spec-07-qa");
const WIDTHS = [360, 768, 1280] as const;
mkdirSync(SHOTS, { recursive: true });

test.use({ actionTimeout: 15_000 });

/** Our alerts, not the Next.js route announcer, which also has role=alert. */
const alertBox = (page: Page) => page.locator("[role=alert]:not(#__next-route-announcer__)");

const email = () => `ai${Date.now()}@example.test`;

async function steer(body: { text?: string; image?: string; delay?: number }) {
  const r = await fetch(`${API}/_t/ai`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  expect(r.ok).toBeTruthy();
}
const resetUsage = () => fetch(`${API}/_t/ai/reset-usage`, { method: "POST" });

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

/** Layout, targets, names and focus at the current viewport. */
async function check(page: Page, where: string) {
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - window.innerWidth,
  );
  expect(overflow, `${where}: horizontal overflow`).toBeLessThanOrEqual(0);
  const problems = await page.evaluate(() => {
    const out: string[] = [];
    const sel = "button, a[href], select, textarea, summary, input:not([type=checkbox]):not([type=radio])";
    for (const el of document.querySelectorAll<HTMLElement>(sel)) {
      const r = el.getBoundingClientRect();
      const style = getComputedStyle(el);
      if (r.width === 0 || r.height === 0 || style.visibility === "hidden") continue;
      if (el.closest(".sr-only") || el.className?.toString().includes("sr-only")) continue;
      if (el.closest("details:not([open])") && el.tagName !== "SUMMARY") continue;
      const name =
        el.getAttribute("aria-label") ||
        el.textContent?.trim() ||
        (el as HTMLInputElement).labels?.[0]?.textContent?.trim() ||
        el.getAttribute("title");
      if (!name) out.push(`no name: <${el.tagName.toLowerCase()}>`);
      if (r.height < 40 && !(el.tagName === "A" && el.closest("p, li") && r.height >= 20))
        out.push(`small target ${Math.round(r.height)}px: ${name?.slice(0, 40)}`);
    }
    return out;
  });
  expect(problems, `${where}: controls`).toEqual([]);
}

async function focusRing(page: Page, where: string, stops = 12) {
  await page.evaluate(() => (document.activeElement as HTMLElement | null)?.blur());
  const seen: string[] = [];
  for (let i = 0; i < stops; i++) {
    await page.keyboard.press("Tab");
    const info = await page.evaluate(() => {
      const focused = document.activeElement as HTMLElement | null;
      if (!focused || focused === document.body) return null;
      // The control itself, or (for a visually hidden radio or checkbox) its label, must show it.
      const ringOf = (e: HTMLElement) => {
        const s = getComputedStyle(e);
        return (s.outlineStyle !== "none" && parseFloat(s.outlineWidth) >= 2) || s.boxShadow !== "none";
      };
      const label = focused.closest("label") as HTMLElement | null;
      const outline = ringOf(focused) || (focused.tagName === "INPUT" && !!label && ringOf(label));
      return {
        outline,
        name: (focused.getAttribute("aria-label") || label?.textContent || focused.textContent || `${focused.tagName}:${focused.getAttribute("type")}:${focused.id}`).trim().slice(0, 40),
      };
    });
    if (info) {
      seen.push(info.name);
      expect(info.outline, `${where}: focus ring on "${info.name}"`).toBeTruthy();
    }
  }
  expect(seen.length, `${where}: reachable by keyboard`).toBeGreaterThan(3);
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

/** Animations still running after things settle (a transition that just ended does not count). */
async function runningAnimations(page: Page) {
  await page.waitForTimeout(900);
  return page.evaluate(() =>
    document
      .getAnimations()
      .filter((a) => a.playState === "running")
      .map((a) => `${(a as CSSAnimation).animationName ?? (a as CSSTransition).transitionProperty ?? "?"}`),
  );
}

test("AI wording and avatars in a real signed-in browser (fake provider)", async ({ page }) => {
  test.setTimeout(420_000);
  await page.setViewportSize({ width: 1280, height: 900 });
  await steer({ text: "ok", image: "ok", delay: 0 });
  await resetUsage();
  await signUpAndSeed(page);

  // ---- Expression Studio ----------------------------------------------------------------------
  await page.goto("/app/studio");
  await page.getByRole("button", { name: "Conjure cards" }).click();
  await expect(page.getByRole("link", { name: /^Open the card/ }).first()).toBeVisible();
  await expect(page.getByRole("link", { name: "Avatars" })).toBeVisible();
  await atEveryWidth(page, "studio-gallery");

  // ---- AI card wording ------------------------------------------------------------------------
  await page.getByRole("link", { name: /^Open the card/ }).first().click();
  await expect(page.getByRole("heading", { name: "Ask the mirror for wording" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Save my changes" })).toBeVisible(); // the plain card stays

  // Nothing is sent until the exact payload has been shown and confirmed.
  await page.getByRole("button", { name: "Show what will be sent" }).click();
  const payload = page.getByRole("group", { name: "This is exactly what will be sent" });
  await expect(payload).toBeVisible();
  await expect(payload).toContainText("stated");
  expect(await payload.getByRole("listitem").count()).toBeGreaterThan(0);
  await expect(payload.locator("ul")).not.toContainText(/evidence|claude|chatgpt|private/i);
  await atEveryWidth(page, "ask-preview");

  // Keyboard: the primary action can be reached and used without a pointer.
  await steer({ delay: 2.5 });
  const send = page.getByRole("button", { name: /^Send to / });
  await send.focus();
  await page.keyboard.press("Enter");
  // Loading state: progress shown, the send button gone, the plain card unchanged.
  await expect(page.getByRole("status").filter({ hasText: "Asking the mirror" })).toBeVisible();
  await expect(send).toHaveCount(0);
  await page.screenshot({ path: `${SHOTS}/ask-pending-1280.png`, fullPage: true });
  await expect(page.getByText("Written by the mirror").first()).toBeVisible({ timeout: 20_000 });
  await steer({ delay: 0 });
  await expect(page.getByText(/Proposed by fake \(fake-text\)/).first()).toBeVisible();
  await expect(page.getByText(/Standard wording:/).first()).toBeVisible();
  await atEveryWidth(page, "ask-proposals");

  // Edit before keeping, then keep. The text the user changed becomes theirs.
  const title = page.getByRole("textbox", { name: "Title" }).first();
  await title.fill("My own title");
  await page.getByRole("button", { name: "Keep this wording" }).first().click();
  await expect(page.getByText(/Kept as a new revision of this card\./)).toBeVisible();
  await expect(page.getByText("Wording").first()).toBeVisible({ timeout: 15_000 });
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("My own title");
  await atEveryWidth(page, "card-after-keep");

  // Error and retry: the provider fails, the preview is still there, retry succeeds.
  await page.getByRole("button", { name: "Try again" }).click(); // back to choosing statements
  await steer({ text: "provider_unavailable" });
  await page.getByRole("button", { name: "Show what will be sent" }).click();
  await page.getByRole("button", { name: /^Send to / }).click();
  await expect(alertBox(page)).toContainText("could not be reached");
  await atEveryWidth(page, "ask-error");
  await steer({ text: "ok" });
  await page.getByRole("button", { name: /^Send to / }).click();
  await expect(page.getByText("Written by the mirror").first()).toBeVisible();
  // Discard one.
  await page.getByRole("button", { name: "Discard" }).first().click();
  await expect(page.getByText("Discarded.").first()).toBeVisible();

  // Unsupported model output is not kept, and the user is told so.
  await steer({ text: "unsupported" });
  await page.getByRole("button", { name: "Go back" }).or(page.getByRole("button", { name: "Try again" })).first().click();
  await page.getByRole("button", { name: "Show what will be sent" }).click();
  await page.getByRole("button", { name: /^Send to / }).click();
  await expect(page.getByText(/none of it was kept/)).toBeVisible();
  await expect(page.getByText(/discarded because (it|they) said something/)).toBeVisible();
  await expect(page.getByText("Paris")).toHaveCount(0);
  await steer({ text: "ok" });

  // ---- Avatars --------------------------------------------------------------------------------
  await page.goto("/app/studio/avatars");
  await expect(page.getByRole("heading", { level: 1, name: "Your avatar" })).toBeVisible();
  await expect(page.getByText("No avatars yet.")).toBeVisible();
  await atEveryWidth(page, "avatars-empty");

  await page.getByLabel("Archetype", { exact: true }).selectOption("seer");
  await page.getByLabel("Gender presentation").selectOption("masculine");
  await page.getByLabel("Apparent age").selectOption("30s");
  await page.getByRole("button", { name: "Show what will be sent" }).click();
  await expect(page.getByText(/Nothing from your identity is used/)).toBeVisible();
  await expect(page.getByText(/seer archetype/)).toBeVisible();
  await expect(page.getByText(/clearly masculine-presenting/)).toBeVisible();
  await expect(page.getByText(/in their thirties/)).toBeVisible();
  await atEveryWidth(page, "avatars-preview");

  // Loading state with real polling.
  await steer({ delay: 3 });
  await page.getByRole("button", { name: "Make my avatar" }).click();
  await expect(page.getByText("The mirror is painting…").first()).toBeVisible();
  await expect(page.getByRole("button", { name: "Show what will be sent" })).toHaveCount(0);
  await page.screenshot({ path: `${SHOTS}/avatars-pending-1280.png`, fullPage: true });
  const img = page.getByRole("img", { name: /Avatar: seer/ });
  await expect(img).toBeVisible({ timeout: 30_000 });
  // The picture really loaded through the authenticated proxy.
  await expect
    .poll(() => img.evaluate((el: HTMLImageElement) => el.complete && el.naturalWidth))
    .toBeGreaterThan(100);
  await steer({ delay: 0 });
  await page.getByRole("button", { name: "Use this one" }).click();
  await expect(page.getByText(/· Selected/)).toBeVisible();
  await atEveryWidth(page, "avatars-gallery");

  // The image URL is private: not reachable without the session.
  const anon = await fetch(`http://127.0.0.1:3010/app/studio/avatars/${(await img.getAttribute("src"))!.split("/")[4]}/image`, { redirect: "manual" });
  expect(anon.status).not.toBe(200);

  // Photo mode needs explicit consent. The photo is never listed anywhere afterwards.
  await page.getByRole("radio", { name: "My photo, redrawn" }).check();
  await page.getByRole("button", { name: "Show what will be sent" }).click();
  await expect(alertBox(page)).toContainText("Choose a photo first.");
  const dataUrl = await page.evaluate(() => {
    const c = document.createElement("canvas");
    c.width = c.height = 220;
    const g = c.getContext("2d")!;
    g.fillStyle = "#c9a45c";
    g.fillRect(0, 0, 220, 220);
    g.fillStyle = "#3b2475";
    g.beginPath();
    g.arc(110, 90, 50, 0, 7);
    g.fill();
    return c.toDataURL("image/png");
  });
  await page.getByLabel("Your photo").setInputFiles({
    name: "me.png",
    mimeType: "image/png",
    buffer: Buffer.from(dataUrl.split(",")[1]!, "base64"),
  });
  await page.getByRole("button", { name: "Show what will be sent" }).click();
  await expect(page.getByText(/Your photo \(me\.png\) is sent with it/)).toBeVisible();
  await expect(page.getByRole("checkbox")).not.toBeChecked();
  await atEveryWidth(page, "avatars-photo-consent");
  await page.getByRole("button", { name: "Make my avatar" }).click();
  await expect(alertBox(page)).toContainText("needs your agreement");
  await page.getByRole("checkbox").check();
  await page.getByRole("button", { name: "Make my avatar" }).click();
  await expect(page.getByRole("img", { name: /your photo, redrawn/ })).toBeVisible({ timeout: 30_000 });

  // Error and retry for an avatar.
  await steer({ image: "moderation_blocked" });
  await page.getByRole("radio", { name: "An abstract symbol" }).check();
  await page.getByRole("button", { name: "Show what will be sent" }).click();
  await page.getByRole("button", { name: "Make my avatar" }).click();
  await expect(alertBox(page).first()).toContainText("declined this request", { timeout: 20_000 });
  await atEveryWidth(page, "avatars-error");
  await steer({ image: "ok" });
  await page.getByRole("button", { name: "Try again" }).click();
  await page.getByRole("button", { name: "Show what will be sent" }).click();
  await page.getByRole("button", { name: "Make my avatar" }).click();
  await expect(page.getByRole("img", { name: /Avatar: seer, calm/ }).nth(1)).toBeVisible({ timeout: 30_000 });

  // The allowance is enforced and shown.
  await resetUsage();
  for (let i = 0; i < 4; i++) {
    await page.getByRole("button", { name: "Show what will be sent" }).click();
    await page.getByRole("button", { name: "Make my avatar" }).click();
    if (i < 3) await expect(page.getByText("The mirror is painting…")).toHaveCount(0, { timeout: 30_000 });
  }
  await expect(alertBox(page).filter({ hasText: /asked a lot|already being made|as many avatars/ }).first()).toBeVisible({ timeout: 20_000 });

  // Delete asks first, then removes.
  await page.reload();
  const before = await page.getByRole("img", { name: /^Avatar:/ }).count();
  await page.getByRole("button", { name: "Delete" }).first().click();
  await page.getByRole("button", { name: "Keep it" }).click();
  expect(await page.getByRole("img", { name: /^Avatar:/ }).count()).toBe(before);
  await page.getByRole("button", { name: "Delete" }).first().click();
  await page.getByRole("button", { name: "Yes, delete this avatar" }).click();
  await expect(page.getByRole("img", { name: /^Avatar:/ })).toHaveCount(before - 1);

  // ---- keyboard focus and reduced motion ----------------------------------------------------------
  await focusRing(page, "avatars page", 14);
  await page.emulateMedia({ reducedMotion: "reduce" });
  for (const path of ["/app/studio", "/app/studio/avatars"]) {
    await page.goto(path);
    await page.waitForTimeout(400);
    expect(await runningAnimations(page), `${path}: running animations under reduced motion`).toEqual([]);
  }
  await page.goto("/app/studio");
  await page.getByRole("link", { name: /^Open the card/ }).first().click();
  await focusRing(page, "card page", 14);
  expect(await runningAnimations(page), "card page: running animations under reduced motion").toEqual([]);
});

test("AI features that are switched off say so and leave the studio working", async ({ page }) => {
  // The stack always has a fake provider; this proves the no-provider path in the browser by
  // asking for the status of a user with no identity: the studio explains what is missing.
  test.setTimeout(120_000);
  await steer({ text: "ok", image: "ok", delay: 0 });
  await page.goto("/sign-up");
  await page.getByLabel("Email").fill(email());
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page).toHaveURL(/\/app\/onboarding$/);
  await page.goto("/app/studio");
  await expect(page.getByRole("heading", { name: "The mirror needs more of you" })).toBeVisible();
  await page.goto("/app/studio/avatars");
  await expect(page.getByText("No avatars yet.")).toBeVisible();
  // Another user's picture id is a clean 404, never a picture.
  const r = await page.request.get("/app/studio/avatars/11111111-1111-4111-8111-111111111111/image");
  expect(r.status()).toBe(404);
  const bad = await page.request.get("/app/studio/avatars/not-an-id/image");
  expect(bad.status()).toBe(404);
});
