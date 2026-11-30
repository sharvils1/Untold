import { expect, test, type Page } from "@playwright/test";
import { mkdirSync } from "node:fs";
import { resolve } from "node:path";

/**
 * Real-browser QA of Discover, People and Circles (spec 10) with two signed-in users in two
 * separate browser contexts. Microsoft Edge, the real Next.js production build, the real UNTOLD
 * API and a throwaway PostgreSQL, signed in through the Supabase Auth test double. No AI provider
 * and no real Supabase is involved.
 */
const PASSWORD = "correct-horse-1";
const BASE = "http://127.0.0.1:3010";
const SHOTS = resolve(__dirname, "../../docs/kiro-usage/screenshots/spec-10-qa");
const WIDTHS = [360, 768, 1280] as const;
mkdirSync(SHOTS, { recursive: true });
test.use({ actionTimeout: 15_000 });

const stamp = Date.now() % 1_000_000;

async function signUp(page: Page, name: string) {
  await page.goto("/sign-up");
  await page.getByLabel("Email").fill(`${name.replace(/\W/g, "")}${Date.now()}@example.test`);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page).toHaveURL(/\/app\/onboarding$/);
  await page.getByLabel("Display name").fill(name);
  for (let i = 0; i < 3; i++) await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("button", { name: "Save and continue" }).click();
  await expect(page).toHaveURL(/\/app\/summon$/);
}

async function addPublicStatement(page: Page, label: string, value: string, isPublic = true) {
  await page.goto("/app/identity");
  const form = page.getByRole("form", { name: "Write your own" });
  await form.getByLabel("Label").fill(label);
  await form.getByLabel("Description").fill(value);
  await form.getByRole("button", { name: "Add to my identity" }).click();
  await expect(page.getByRole("heading", { name: label, level: 3 })).toBeVisible();
  if (!isPublic) return;
  await page.getByRole("link", { name: new RegExp(label) }).first().click();
  await page.getByRole("button", { name: "Make public…" }).click();
  await page.getByRole("button", { name: `Yes, make “${label}” public` }).click();
  await expect(page.getByText("This is eligible for your public profile.")).toBeVisible();
}

async function publishPage(page: Page, handle: string) {
  await page.goto("/app/publish");
  await page.getByLabel("Your public address").fill(handle);
  await page.getByRole("button", { name: "Claim this handle" }).click();
  await expect(page.getByText("Nothing is public yet.")).toBeVisible();
  await page.getByLabel(/Show my display name/).check();
  await page.getByRole("button", { name: "Preview what visitors will see" }).click();
  await page.getByLabel(/publish exactly this/i).check();
  await page.getByRole("button", { name: "Publish", exact: true }).click();
  await expect(page.getByText("Your page is public.")).toBeVisible();
}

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
      if (el.closest("#__next-route-announcer__") || el.className?.toString().includes("sr-only"))
        continue;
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
  const s = await page.evaluate(() => ({
    h1: document.querySelectorAll("h1").length,
    main: document.querySelectorAll("main, [role=main]").length,
    unnamedImages: [...document.querySelectorAll("img")].filter((i) => !i.hasAttribute("alt")).length,
    unlabelled: [...document.querySelectorAll("input:not([type=hidden]), select, textarea")].filter(
      (i) =>
        !(i as HTMLInputElement).labels?.length &&
        !i.getAttribute("aria-label") &&
        !i.getAttribute("aria-labelledby"),
    ).length,
  }));
  expect(s.h1, `${where}: one h1`).toBe(1);
  expect(s.main, `${where}: one main`).toBe(1);
  expect(s.unnamedImages, `${where}: alt text`).toBe(0);
  expect(s.unlabelled, `${where}: labelled inputs`).toBe(0);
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

async function focusRing(page: Page, where: string, stops = 8) {
  await page.evaluate(() => (document.activeElement as HTMLElement | null)?.blur());
  let seen = 0;
  for (let i = 0; i < stops; i++) {
    await page.keyboard.press("Tab");
    const info = await page.evaluate(() => {
      const f = document.activeElement as HTMLElement | null;
      if (!f || f === document.body) return null;
      const ring = (e: HTMLElement) => {
        const s = getComputedStyle(e);
        return (s.outlineStyle !== "none" && parseFloat(s.outlineWidth) >= 2) || s.boxShadow !== "none";
      };
      const label = f.closest("label") as HTMLElement | null;
      return { ok: ring(f) || (f.tagName === "INPUT" && !!label && ring(label)), name: f.textContent?.slice(0, 30) };
    });
    if (info) {
      seen++;
      expect(info.ok, `${where}: focus ring on "${info.name}"`).toBeTruthy();
    }
  }
  expect(seen, `${where}: reachable by keyboard`).toBeGreaterThan(3);
}

test("two people find each other, connect, share Circles and block (no AI, no real services)", async ({
  page,
  browser,
}) => {
  test.setTimeout(400_000);
  await page.setViewportSize({ width: 1280, height: 900 });
  const a = `mira_${stamp}`;
  const b = `rook_${stamp}`;
  const ctx2 = await browser.newContext({ baseURL: BASE, viewport: { width: 1280, height: 900 } });
  const page2 = await ctx2.newPage();

  // ---- two people with pages and one public statement in common -----------------------------
  await signUp(page, "Mira Moon");
  await addPublicStatement(page, "Folk tales", "Likes reading folk tales.");
  await addPublicStatement(page, "Secret hobby", "Private to Mira.", false);
  await signUp(page2, "Rook Reed");
  await addPublicStatement(page2, "Folk tales", "Collects tales.");
  await addPublicStatement(page2, "Secret hobby", "Private to Rook.", false);

  // ---- empty states before anyone is published ---------------------------------------------
  await page2.goto("/app/discover");
  await expect(page2.getByText("No one else has published yet")).toBeVisible();
  await expect(page2.getByText("To follow or connect, publish your own page first")).toBeVisible();
  await atEveryWidth(page2, "discover-empty");
  await page2.goto("/app/people");
  await expect(page2.getByText("You are not following anyone yet.")).toBeVisible();
  await atEveryWidth(page2, "people-empty");
  await page2.goto("/app/circles");
  await expect(page2.getByText("No public Circles yet. Start one.")).toBeVisible();
  await expect(page2.getByRole("form", { name: "Create Circle" })).toHaveCount(0);

  await publishPage(page, a);
  await publishPage(page2, b);

  // ---- discovery: only what is public, with the reason --------------------------------------
  await page2.goto("/app/discover");
  const miraCard = page2.getByRole("listitem").filter({ hasText: "Mira Moon" }).first();
  await expect(miraCard).toBeVisible();
  await expect(miraCard.getByText(/You both: Folk tales/)).toBeVisible();
  await expect(miraCard.getByRole("link", { name: /View page of Mira Moon/ })).toHaveAttribute("href", `/u/${a}`);
  const html = await page2.content();
  expect(html).not.toContain("Secret hobby");
  expect(html).not.toContain("Private to Mira");
  await expect(page2.getByRole("button", { name: /message|chat|comment/i })).toHaveCount(0);
  await atEveryWidth(page2, "discover");
  await focusRing(page2, "discover");

  // ---- follow and connect -------------------------------------------------------------------
  await miraCard.getByRole("button", { name: "Follow" }).click();
  await expect(miraCard.getByRole("button", { name: "Unfollow" })).toBeVisible();
  await miraCard.getByRole("button", { name: "Connect" }).click();
  await expect(miraCard.getByRole("button", { name: "Cancel request" })).toBeVisible();

  await page.goto("/app/people");
  await expect(page.getByText("Rook Reed started following you")).toBeVisible();
  await expect(page.getByText("Rook Reed wants to connect")).toBeVisible();
  await expect(page.getByRole("heading", { name: /Wants to connect with you/ })).toBeVisible();
  await atEveryWidth(page, "people-requests");
  await page.getByRole("button", { name: "Mark all as read" }).click();
  await expect(page.getByRole("button", { name: "Mark all as read" })).toHaveCount(0);
  await page.getByRole("button", { name: "Accept" }).click();
  await expect(page.getByText("No requests waiting.")).toBeVisible();
  await expect(page.getByRole("heading", { name: /^Connections/ })).toBeVisible();
  await expect(page.getByRole("list").filter({ hasText: "Rook Reed" }).first()).toBeVisible();
  await page2.goto("/app/people");
  await expect(page2.getByText("Mira Moon accepted your connection")).toBeVisible();
  await atEveryWidth(page, "people-connected");

  // ---- Circles: public join, private request and approval -----------------------------------
  await page.goto("/app/circles");
  await page.getByLabel("Name").fill("Night readers");
  await page.getByLabel("Description").fill("We read at night.");
  await page.getByRole("button", { name: "Create Circle" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Night readers" })).toBeVisible();
  await atEveryWidth(page, "circle-owner");
  await page.goto("/app/circles");
  await page.getByLabel("Name").fill("Closed circle");
  await page.getByRole("radio", { name: /Private/ }).check();
  await page.getByRole("button", { name: "Create Circle" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Closed circle" })).toBeVisible();
  const privateUrl = page.url();

  await page2.goto("/app/circles");
  await expect(page2.getByRole("link", { name: "Night readers" })).toBeVisible();
  await expect(page2.getByText("Closed circle")).toHaveCount(0); // private: not listed
  await atEveryWidth(page2, "circles-list");
  await page2.getByRole("link", { name: "Night readers" }).click();
  await page2.getByRole("button", { name: "Join. Your handle will be listed." }).click();
  await expect(page2.getByRole("button", { name: "Leave" })).toBeVisible();
  await expect(page2.getByText("Rook Reed")).toBeVisible();
  await atEveryWidth(page2, "circle-member");

  await page2.goto(privateUrl);
  await expect(page2.getByText("The member list is for members only.")).toBeVisible();
  await page2.getByRole("button", { name: "Ask to join" }).click();
  await expect(page2.getByText(/Request sent/)).toBeVisible();
  await page.goto(privateUrl);
  await expect(page.getByRole("heading", { name: "Requests to join" })).toBeVisible();
  await atEveryWidth(page, "circle-requests");
  await page.getByRole("button", { name: "Approve" }).click();
  await expect(page.getByText("No requests waiting.")).toBeVisible();
  await page2.goto(privateUrl);
  await expect(page2.getByRole("button", { name: "Leave" })).toBeVisible();
  await expect(page2.getByRole("heading", { name: "Members" })).toBeVisible();

  // Owner moderation: appoint, then remove and ban with a confirmation step.
  await page.reload();
  await page.getByRole("button", { name: "Make moderator" }).click();
  await expect(page.getByRole("button", { name: "Make member" })).toBeVisible();
  await page.getByRole("button", { name: "Remove and ban" }).click();
  await expect(page.getByRole("group", { name: /Remove and ban\?/ })).toBeVisible();
  await page.getByRole("button", { name: "Cancel" }).click();
  await expect(page.getByText("Rook Reed")).toBeVisible();

  // ---- block: both disappear from each other, nobody is told --------------------------------
  await page.goto("/app/discover");
  await expect(page.getByRole("listitem").filter({ hasText: "Rook Reed" }).first()).toBeVisible();
  const rookCard = page.getByRole("listitem").filter({ hasText: "Rook Reed" }).first();
  await rookCard.getByRole("button", { name: "Block" }).click();
  await expect(rookCard.getByRole("group")).toContainText("They are not told");
  await rookCard.getByRole("button", { name: /^Yes, block/ }).click();
  await expect(page.getByText("No one else has published yet")).toBeVisible();
  await page.goto("/app/people");
  await expect(page.getByRole("heading", { name: /^Blocked/ })).toBeVisible();
  await expect(page.getByText("You have not blocked anyone.")).toHaveCount(0);
  await atEveryWidth(page, "people-blocked");
  await page2.goto("/app/discover");
  await expect(page2.getByText("No one else has published yet")).toBeVisible();
  await page2.goto("/app/people");
  await expect(page2.getByText("No requests sent.")).toBeVisible();
  await expect(page2.getByText("You have not blocked anyone.")).toBeVisible(); // the blocked person learns nothing
  await page2.goto("/app/circles");
  await expect(page2.getByRole("link", { name: "Night readers" }).first()).toBeVisible(); // still a member
  await page2.goto("/app/circles/00000000-0000-4000-8000-000000000000");
  await expect(page2.getByRole("heading", { name: "This reflection does not exist" })).toBeVisible();

  // Unblock restores nothing and the person is findable again.
  await page.goto("/app/people");
  await page.getByRole("button", { name: "Unblock" }).click();
  await page.goto("/app/discover");
  await expect(page.getByRole("listitem").filter({ hasText: "Rook Reed" }).first()).toBeVisible();
  await expect(
    page.getByRole("listitem").filter({ hasText: "Rook Reed" }).first().getByRole("button", { name: "Unfollow" }),
  ).toHaveCount(0);
  await ctx2.close();
});

test("signed-out visitors cannot reach social pages", async ({ page }) => {
  for (const path of ["/app/discover", "/app/people", "/app/circles"]) {
    await page.goto(path);
    await expect(page).toHaveURL(/\/sign-in/);
  }
});
