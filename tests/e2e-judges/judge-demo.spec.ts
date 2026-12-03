import { expect, test, type Page } from "@playwright/test";
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { judgePaths } from "../../apps/web/src/copy/judges";
import { DEMO_HANDLES, demoCopy } from "../../apps/web/src/lib/demo";

/**
 * The public judge demo, in a seeded local stack, with no sign-in. Each test gets a fresh browser
 * context, so every test that does not sign in IS an incognito visit.
 */
const API = "http://127.0.0.1:8010";
const SLUGS = [
  "impossible-idea",
  "haunted-experience",
  "find-your-people",
  "behind-the-mirror",
  "simplicity-by-design",
  "under-the-hood",
];
const VIEWPORTS = [
  ["desktop", { width: 1280, height: 800 }],
  ["360px", { width: 360, height: 740 }],
] as const;

// Statements the seed wrote as PRIVATE for the community (parsed from the seed data itself).
const PEOPLE = readFileSync(resolve(__dirname, "../../tools/demo/people.py"), "utf8");
const PRIVATE = [...PEOPLE.matchAll(/\(\s*"\w+",\s*"([^"]+)",\s*"([^"]+)",\s*False,?\s*\)/g)].map(
  (m) => ({ label: m[1]!, value: m[2]! }),
);

test.use({ actionTimeout: 15_000 });

async function noOverflow(page: Page, where: string) {
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow, `${where}: horizontal overflow`).toBeLessThanOrEqual(0);
}

async function waitSettled(page: Page) {
  await page.waitForLoadState("domcontentloaded");
  // The root loading boundary streams a fallback first; wait for the real page to replace it.
  await expect(page.getByText("One moment.")).toHaveCount(0, { timeout: 20_000 });
  await expect(page.getByText("Polishing the glass")).toHaveCount(0, { timeout: 20_000 });
}

/** Every link in the page body that stays on this site and is not the explicit way out. */
async function internalLinks(page: Page): Promise<string[]> {
  return page.evaluate(() => {
    const out = new Set<string>();
    for (const a of document.querySelectorAll<HTMLAnchorElement>("main a[href]")) {
      if (a.hasAttribute("data-full-product")) continue;
      const u = new URL(a.href, location.href);
      if (u.origin !== location.origin) continue;
      out.add(u.pathname + u.search);
    }
    return [...out];
  });
}

test.describe("anonymous judges can walk every path", () => {
  for (const [label, viewport] of VIEWPORTS) {
    test.describe(label, () => {
      test.use({ viewport });

      for (const slug of SLUGS) {
        test(`path ${slug}: every step opens without sign-in`, async ({ page }) => {
          await page.goto(`/judges/${slug}`);
          await waitSettled(page);
          await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
          await noOverflow(page, slug);
          const steps = await page
            .locator("main ol a")
            .evaluateAll((as) => as.map((a) => (a as HTMLAnchorElement).href));
          expect(steps.length).toBeGreaterThanOrEqual(4);
          for (const href of steps) {
            const url = new URL(href);
            if (url.hostname === "github.com") continue; // repository evidence: external, public
            const response = await page.goto(href);
            await waitSettled(page);
            // A link to a section of the page you are already on is not a new navigation.
            if (response) expect(response.status(), href).toBe(200);
            const here = new URL(page.url());
            expect(here.pathname, `${href} redirected`).toMatch(/^\/judges\/demo\//);
            expect(here.pathname).not.toMatch(/sign-in|sign-up|^\/app/);
            await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
            await expect(page.getByRole("note").first()).toContainText(/fictional|synthetic/i);
            await noOverflow(page, href);
            expect(here.searchParams.get("path"), href).toBe(slug);
          }
        });
      }

      test("a crawl from the landing page never leaves the public demo", async ({ page }) => {
        const seen = new Set<string>(["/judges"]);
        const queue = ["/judges"];
        const keyOf = (u: string) => u.split("?")[0]!;
        const visitedKeys = new Set<string>();
        while (queue.length > 0 && visitedKeys.size < 90) {
          const target = queue.shift()!;
          if (visitedKeys.has(keyOf(target))) continue;
          visitedKeys.add(keyOf(target));
          const response = await page.goto(target);
          await waitSettled(page);
          if (response) expect(response.status(), target).toBe(200);
          const here = new URL(page.url());
          expect(here.pathname, `${target} landed on ${here.pathname}`).toMatch(/^\/judges/);
          await noOverflow(page, target);
          for (const next of await internalLinks(page)) {
            const path = next.split("?")[0]!;
            expect(path, `link ${next} on ${target}`).toMatch(/^\/judges/);
            if (!seen.has(next)) {
              seen.add(next);
              queue.push(next);
            }
          }
        }
        expect([...visitedKeys].some((k) => k.startsWith("/judges/demo/people/"))).toBe(true);
        expect(visitedKeys.has("/judges/demo/reconcile")).toBe(true);
        expect(visitedKeys.has("/judges/demo/cards")).toBe(true);
        expect(visitedKeys.has("/judges/demo/avatars")).toBe(true);
        expect(visitedKeys.has("/judges/demo/discover")).toBe(true);
      });
    });
  }

  test("the only way out of the demo is the explicit link into the full product", async ({
    page,
  }) => {
    await page.goto("/judges/demo/discover");
    await waitSettled(page);
    const way = page.locator("[data-full-product]");
    await expect(way).toHaveText("Enter the full product");
    await way.click();
    await expect(page).toHaveURL(/\/sign-in/);
  });

  test("unknown demo pages are real 404s, and /judges/demo opens the discoveries", async ({
    page,
  }) => {
    expect((await page.goto("/judges/demo/people/ghostwriter"))?.status()).toBe(404);
    expect((await page.goto("/judges/demo/people/not-a-handle"))?.status()).toBe(404);
    expect((await page.goto("/judges/nope"))?.status()).toBe(404);
    await page.goto("/judges/demo");
    await expect(page).toHaveURL(/\/judges\/demo\/discover$/);
  });
});

test.describe("what the demo shows", () => {
  test("discoveries list the fictional community with reasons and labels", async ({ page }) => {
    await page.goto("/judges/demo/discover?path=find-your-people");
    await waitSettled(page);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("Found through who they are");
    await expect(page.locator(`[title="${demoCopy.badgeTitle}"]`)).toHaveCount(DEMO_HANDLES.length);
    await expect(page.getByText(/both: Folklore \(interest\)/).first()).toBeVisible();
    await expect(page.getByRole("heading", { name: "Circles in the demo world" })).toBeVisible();
    await expect(page.getByText("Lantern Readers").first()).toBeVisible();
    await expect(page.getByText("Private Circle, by request").first()).toBeVisible();
    for (const handle of DEMO_HANDLES) {
      await expect(page.locator(`a[href^="/judges/demo/people/${handle}"]`).first()).toBeVisible();
    }
    // Different paths emphasise different people.
    const titleA = await page.getByRole("heading", { level: 1 }).textContent();
    await page.goto("/judges/demo/discover?path=haunted-experience");
    expect(await page.getByRole("heading", { level: 1 }).textContent()).not.toBe(titleA);
  });

  test("public profiles and cards work anonymously, and the guest page shows its decisions", async ({
    page,
  }) => {
    await page.goto("/judges/demo/people/mirror_guest?path=impossible-idea");
    await waitSettled(page);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("Mirror Guest");
    await expect(page.locator(`[title="${demoCopy.badgeTitle}"]`)).toHaveCount(1);
    await expect(page.getByText("Plans the work, improvises the play").first()).toBeVisible();
    await expect(page.getByText("Walks after dark").first()).toBeVisible();
    // Kept private by the guest: not on the public page.
    await expect(page.getByText("Asks before asserting")).toHaveCount(0);
    await expect(page.getByText("Cabinet of found objects")).toHaveCount(0);
    await expect(page.getByRole("heading", { name: "What this page is built from" })).toBeVisible();
    await page.goto("/judges/demo/cards");
    await waitSettled(page);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("Identity cards");
    expect(await page.locator("figure").count()).toBeGreaterThanOrEqual(DEMO_HANDLES.length);
  });

  test("the reconciliation replay is viewable without authentication", async ({ page }) => {
    await page.goto("/judges/demo/reconcile?path=impossible-idea");
    await waitSettled(page);
    await expect(page.getByRole("heading", { name: "Two synthetic sources" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "ChatGPT (synthetic sample)" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Claude (synthetic sample)" })).toBeVisible();
    for (const h of [
      "Conflicts",
      "Described differently",
      "Agreement",
      "Mentioned by one source",
    ]) {
      await expect(page.getByRole("heading", { name: h })).toBeVisible();
    }
    await expect(page.getByText("Planner / Improviser")).toBeVisible();
    await expect(page.getByText(/The guest wrote their own version/)).toBeVisible();
    await expect(page.getByText(/Rejected by the guest/)).toBeVisible();
    // Anchors the paths link to scroll into place.
    await page.goto("/judges/demo/reconcile?path=impossible-idea#groups");
    await expect(page.locator("#groups")).toBeInViewport({ timeout: 10_000 });
  });

  test("the replay shows what the live seeded account reports", async ({ page, request }) => {
    // The walkthrough is generated, so check it against the real seeded judge account.
    const auth = await request.post("http://127.0.0.1:54421/auth/v1/token?grant_type=password", {
      headers: { apikey: "local-test-anon-key" },
      data: { email: "judge@demo.untold.example", password: "demo-passw0rd-untold" },
    });
    const token = (await auth.json()).access_token as string;
    const live = await (
      await request.get(`${API}/api/reconciliation/latest`, {
        headers: { Authorization: `Bearer ${token}` },
      })
    ).json();
    await page.goto("/judges/demo/reconcile");
    await waitSettled(page);
    const chips = await page.getByRole("list", { name: "Result" }).textContent();
    expect(chips).toContain(`${live.summary.contradiction} conflicts`);
    expect(chips).toContain(`${live.summary.variation} described differently`);
    expect(chips).toContain(`${live.summary.agreement} agreements`);
    expect(chips).toContain(`${live.summary.unique} one source`);
    expect(chips).toContain(`${live.summary.decided} decided`);
  });
});

test.describe("avatars", () => {
  test("approved published portraits load anonymously and nothing can generate more", async ({
    page,
    request,
  }) => {
    await page.goto("/judges/demo/avatars");
    await waitSettled(page);
    const imgs = page.locator("main figure img");
    const count = await imgs.count();
    expect(count).toBeGreaterThanOrEqual(1);
    for (let i = 0; i < count; i++) {
      await expect(imgs.nth(i)).toBeVisible();
      const loaded = await imgs
        .nth(i)
        .evaluate(
          (el) => (el as HTMLImageElement).complete && (el as HTMLImageElement).naturalWidth > 0,
        );
      expect(loaded, `portrait ${i}`).toBe(true);
      const src = (await imgs.nth(i).getAttribute("src"))!;
      expect(src).toMatch(/^\/u\/[a-z0-9_]+\/avatar$/);
      const r = await request.get(src);
      expect(r.status()).toBe(200);
      expect(r.headers()["content-type"]).toMatch(/^image\//);
    }
    await expect(page.getByText(/placeholder|not AI-generated/i).first()).toBeVisible();
    await expect(page.locator("main button, main input, main form")).toHaveCount(0);
    // A person with no published portrait has no image, and the route says so honestly.
    expect((await request.get("/u/oren_hale/avatar")).status()).toBe(404);
  });

  test("private avatar storage and drafts are not reachable anonymously", async ({
    page,
    request,
  }) => {
    const id = "00000000-0000-4000-8000-000000000001";
    expect((await request.get(`${API}/api/avatars/${id}/image`)).status()).toBe(401);
    expect((await request.get(`${API}/api/avatars`)).status()).toBe(401);
    const studio = await page.goto(`/app/studio/avatars/${id}/image`);
    expect(new URL(page.url()).pathname).toBe("/sign-in");
    expect(studio?.headers()["content-type"] ?? "").not.toMatch(/^image\//);
  });
});

test.describe("anonymous visitors cannot read private data or change anything", () => {
  test("the public API returns only the allowlisted fields and no private content", async ({
    request,
  }) => {
    const allowed = [
      "attributes",
      "cards",
      "display_name",
      "handle",
      "has_avatar",
      "interests",
      "introduction",
      "published_at",
    ];
    for (const handle of DEMO_HANDLES) {
      const r = await request.get(`${API}/api/public/profiles/${handle}`);
      expect(r.status(), handle).toBe(200);
      const text = await r.text();
      expect(Object.keys(JSON.parse(text)).sort(), handle).toEqual(allowed);
      const body = text.toLowerCase();
      expect(body, handle).not.toContain('"evidence"');
      expect(body, handle).not.toContain("demo.untold.example");
      expect(body, handle).not.toContain("user_id");
      for (const p of PRIVATE) {
        expect(body, `${handle} leaks "${p.label}"`).not.toContain(p.label.toLowerCase());
        expect(body, `${handle} leaks "${p.value}"`).not.toContain(p.value.toLowerCase());
      }
    }
    expect(PRIVATE.length).toBeGreaterThanOrEqual(14);
  });

  test("anonymous requests to private reads are refused", async ({ request }) => {
    for (const path of [
      "/api/identity",
      "/api/identity/revisions",
      "/api/identity/snapshots",
      "/api/reconciliation/latest",
      "/api/extraction/imports",
      "/api/cards",
      "/api/avatars",
      "/api/ai/status",
      "/api/discover",
      "/api/people/followers",
      "/api/notifications",
      "/api/circles",
      "/api/circles/discover",
      "/api/me",
      "/api/me/public-profile",
    ]) {
      const r = await request.get(`${API}${path}`);
      expect(r.status(), `GET ${path}`).toBe(401);
    }
  });

  test("anonymous requests cannot create, edit, delete, follow, join, reconcile or call AI", async ({
    request,
  }) => {
    const id = "00000000-0000-4000-8000-000000000001";
    const writes: [string, string, unknown][] = [
      ["POST", "/api/identity/attributes", { category: "custom", label: "x", value: "y" }],
      ["PATCH", `/api/identity/attributes/${id}`, { expected_version: 1, visibility: "public" }],
      ["POST", `/api/identity/attributes/${id}/remove`, {}],
      ["POST", "/api/identity/erase", {}],
      ["PUT", "/api/me/profile", { display_name: "x", introduction: "y", interests: [] }],
      ["POST", "/api/extraction/imports", { provider: "chatgpt", text: "{}" }],
      ["DELETE", `/api/extraction/imports/${id}`, undefined],
      ["PATCH", `/api/review/discoveries/${id}`, { action: "confirm" }],
      ["POST", "/api/reconciliation/runs", {}],
      ["POST", `/api/reconciliation/groups/${id}/decisions`, { run_id: id, action: "defer" }],
      [
        "POST",
        "/api/identity/promotions",
        { group_id: id, run_id: id, decision_id: 1, confirm: true },
      ],
      ["POST", "/api/cards/generate", { expected_identity_revision: 0 }],
      ["DELETE", `/api/cards/${id}`, undefined],
      ["POST", "/api/avatars/preview", { mode: "archetype" }],
      ["POST", "/api/avatars", {}],
      ["POST", `/api/avatars/${id}/select`, {}],
      ["DELETE", `/api/avatars/${id}`, undefined],
      ["PUT", "/api/me/public-profile/handle", { handle: "intruder" }],
      ["POST", "/api/me/public-profile/publish", {}],
      ["POST", "/api/follows/mira_vale", {}],
      ["DELETE", "/api/follows/mira_vale", undefined],
      ["POST", "/api/connections", { handle: "mira_vale" }],
      ["POST", `/api/connections/${id}/accept`, {}],
      ["POST", "/api/blocks", { handle: "mira_vale" }],
      ["POST", "/api/circles", { name: "x", visibility: "public" }],
      ["POST", `/api/circles/${id}/join`, {}],
      ["DELETE", `/api/circles/${id}`, undefined],
      ["POST", "/api/notifications/read", {}],
      ["POST", "/api/account/delete", { confirm: true, phrase: "DELETE MY ACCOUNT" }],
    ];
    for (const [method, path, data] of writes) {
      const r = await request.fetch(`${API}${path}`, { method, data });
      expect(r.status(), `${method} ${path}`).toBe(401);
    }
    // The AI proposal endpoints are covered by the same refusal (no key, no spend).
    for (const path of ["/api/cards/preview", "/api/cards/proposals"]) {
      const r = await request.fetch(`${API}${path}`, { method: "POST", data: {} });
      expect([401, 404, 405], path).toContain(r.status());
    }
  });

  test("the demo pages themselves have no form, button or input to change anything", async ({
    page,
  }) => {
    for (const path of [
      "/judges/demo/discover",
      "/judges/demo/reconcile",
      "/judges/demo/cards",
      "/judges/demo/avatars",
      "/judges/demo/people/mirror_guest",
    ]) {
      await page.goto(path);
      await waitSettled(page);
      await expect(
        page.locator("main form, main button, main input, main select, main textarea"),
      ).toHaveCount(0);
    }
  });

  test("the demo pages make no authenticated request from the browser", async ({ page }) => {
    const requests: string[] = [];
    page.on("request", (r) => {
      requests.push(`${r.method()} ${new URL(r.url()).pathname}`);
    });
    for (const path of ["/judges/demo/discover", "/judges/demo/reconcile", "/judges/demo/cards"]) {
      await page.goto(path);
      await waitSettled(page);
    }
    expect(requests.filter((r) => !r.startsWith("GET "))).toEqual([]);
    expect(requests.filter((r) => /\/api\/|\/app\//.test(r))).toEqual([]);
  });
});

test.describe("a signed-in user's own data never appears in the demo", () => {
  test("a real user with a private statement sees the same demo as an anonymous visitor", async ({
    page,
    browser,
  }) => {
    const email = `sentinel${Date.now()}@example.test`;
    const SENTINEL = { label: "Sentinel private label", value: "Sentinel private words zq9" };
    await page.goto("/sign-up");
    await page.getByLabel("Email").fill(email);
    await page.getByLabel("Password").fill("correct-horse-1");
    await page.getByRole("button", { name: "Create account" }).click();
    await expect(page).toHaveURL(/\/app\/onboarding$/);
    await page.getByLabel("Display name").fill("Sentinel Person");
    for (let i = 0; i < 3; i++) await page.getByRole("button", { name: "Continue" }).click();
    await page.getByRole("button", { name: "Save and continue" }).click();
    await page.goto("/app/identity");
    const form = page.getByRole("form", { name: "Write your own" });
    await form.getByLabel("Label").fill(SENTINEL.label);
    await form.getByLabel("Description").fill(SENTINEL.value);
    await form.getByRole("button", { name: "Add to my identity" }).click();
    await expect(page.getByText(SENTINEL.label).first()).toBeVisible();

    const handlesOf = async (p: Page) =>
      p
        .locator('main a[href^="/judges/demo/people/"]')
        .evaluateAll((as) => [...new Set(as.map((a) => (a as HTMLAnchorElement).pathname))].sort());
    const visit = async (p: Page, path: string) => {
      await p.goto(new URL(path, "http://127.0.0.1:3010").toString());
      await waitSettled(p);
      return (await p.locator("body").textContent()) ?? "";
    };
    const anonymous = await (await browser.newContext()).newPage();
    for (const path of [
      "/judges/demo/discover?path=find-your-people",
      "/judges/demo/reconcile",
      "/judges/demo/cards",
      "/judges/demo/avatars",
      "/judges/demo/people/mirror_guest",
      "/judges/impossible-idea",
    ]) {
      const signedIn = await visit(page, path);
      for (const secret of [SENTINEL.label, SENTINEL.value, "Sentinel Person", email]) {
        expect(signedIn, `${path} shows ${secret}`).not.toContain(secret);
      }
      const asVisitor = await visit(anonymous, path);
      // Apart from the header, the page is the same for both.
      expect(signedIn.includes("Sign out")).toBe(true);
      expect(asVisitor.includes("Sign out")).toBe(false);
      if (path.includes("discover")) {
        expect(await handlesOf(page)).toEqual(await handlesOf(anonymous));
      }
    }
    await anonymous.context().close();
  });
});

test.describe("privacy of the people pages", () => {
  test("no community private statement appears on any demo page", async ({ page }) => {
    const pages = [
      "/judges/demo/discover",
      "/judges/demo/cards",
      "/judges/demo/avatars",
      ...DEMO_HANDLES.map((h) => `/judges/demo/people/${h}`),
    ];
    for (const path of pages) {
      await page.goto(path);
      await waitSettled(page);
      const text = ((await page.locator("body").textContent()) ?? "").toLowerCase();
      for (const p of PRIVATE) {
        expect(text, `${path} shows "${p.label}"`).not.toContain(p.label.toLowerCase());
        expect(text, `${path} shows "${p.value}"`).not.toContain(p.value.toLowerCase());
      }
      expect(text).not.toContain("demo.untold.example");
    }
  });

  test("the replay shows only synthetic, labelled material and no accounts", async ({ page }) => {
    await page.goto("/judges/demo/reconcile");
    await waitSettled(page);
    const text = ((await page.locator("body").textContent()) ?? "").toLowerCase();
    expect(text).not.toContain("demo.untold.example");
    for (const p of PRIVATE) expect(text).not.toContain(p.label.toLowerCase());
    expect((text.match(/synthetic demo evidence/g) ?? []).length).toBeGreaterThan(10);
  });
});

test.describe("themes, labels and portraits", () => {
  for (const [label, viewport] of VIEWPORTS) {
    for (const path of judgePaths) {
      test(`path ${path.slug} (${label}): the exact theme label follows the judge through the whole journey`, async ({
        page,
      }) => {
        await page.setViewportSize(viewport);
        const expectedLabel = `Exploring: ${path.name} (${path.lens})`;
        // landing -> the path -> discoveries -> reconciliation -> cards -> avatars -> a profile
        await page.goto("/judges");
        await waitSettled(page);
        await page.locator(`a[href="/judges/${path.slug}"]`).first().click();
        await expect(page).toHaveURL(new RegExp(`/judges/${path.slug}$`));
        await expect(page.getByRole("heading", { level: 1 })).toHaveText(path.name);
        const journey = [
          ["Discoveries", /\/judges\/demo\/discover/],
          ["Reconciliation", /\/judges\/demo\/reconcile/],
          ["Cards", /\/judges\/demo\/cards/],
          ["Avatars", /\/judges\/demo\/avatars/],
        ] as const;
        // enter the demo through the path's own first demo step
        await page.locator("main ol a[href^='/judges/demo/']").first().click();
        await expect(page).toHaveURL(/\/judges\/demo\//);
        await expect(page.getByText(/^Exploring:/)).toHaveText(expectedLabel);
        await waitSettled(page);
        const visited: string[] = [new URL(page.url()).pathname];
        for (const [name, pattern] of journey) {
          await page
            .locator(`nav[aria-label="Judge demo"]`)
            .getByRole("link", { name, exact: true })
            .click();
          await expect(page).toHaveURL(pattern);
          await waitSettled(page);
          visited.push(new URL(page.url()).pathname);
          await expect(page.getByText(/^Exploring:/)).toHaveText(expectedLabel);
        }
        await page.locator("main a[href^='/judges/demo/people/']").first().click();
        await expect(page).toHaveURL(/\/judges\/demo\/people\/[a-z_]+/);
        await waitSettled(page);
        visited.push(new URL(page.url()).pathname);
        await expect(page.getByText(/^Exploring:/)).toHaveText(expectedLabel);
        // every page on the way: whole label, correct back link, nothing blank, nothing signed-in
        for (const pathname of visited) {
          expect(pathname).toMatch(/^\/judges\/demo\//);
        }
        const back = page.locator(`nav[aria-label="Judge demo"] a[href="/judges/${path.slug}"]`);
        await expect(back).toHaveText(`Back to ${path.name}`);
        // Visible text only: textContent would also read the page's inline scripts.
        const text = await page.locator("body").innerText();
        expect(text).not.toMatch(/Exploring:\s*\(|\(\s*\)|Back to\s*$/m);
        await noOverflow(page, `${path.slug} ${label}`);
        // and the back link really goes back to the path the judge chose
        await back.click();
        await expect(page).toHaveURL(new RegExp(`/judges/${path.slug}$`));
        await expect(page.getByRole("heading", { level: 1 })).toHaveText(path.name);
      });
    }
  }

  test("a missing, unknown or odd path falls back to a plain default in the real browser", async ({
    page,
  }) => {
    const cases = ["", "?path=", "?path=nope", "?path=%20%20", "?path=a&path=b", "?path=../../app"];
    for (const query of cases) {
      for (const route of ["discover", "reconcile", "cards", "avatars", "people/mirror_guest"]) {
        await page.goto(`/judges/demo/${route}${query}`);
        await waitSettled(page);
        expect(new URL(page.url()).pathname, `${route}${query}`).toBe(`/judges/demo/${route}`);
        await expect(page.getByText(/^Exploring:/), `${route}${query}`).toHaveText(
          "Exploring: the whole demo world",
        );
        await expect(
          page.getByRole("link", { name: "Choose a path", exact: true }),
        ).toHaveAttribute("href", "/judges#paths");
        // No path chosen: no "Back to <path>" link in the demo navigation (the profile page's own
        // "Back to the discoveries" link is a different thing).
        await expect(
          page.locator('nav[aria-label="Judge demo"] a', { hasText: /^Back to / }),
        ).toHaveCount(0);
        // and no link carries a path that was never chosen
        expect(await page.locator("main a[href*='path=']").count(), `${route}${query}`).toBe(0);
      }
    }
    // A valid slug in capitals still finds its theme.
    await page.goto("/judges/demo/discover?path=FIND-YOUR-PEOPLE");
    await waitSettled(page);
    await expect(page.getByText(/^Exploring:/)).toHaveText(
      "Exploring: Find Your People (Community)",
    );
  });

  test("the replay separates source observations from the promoted public identity", async ({
    page,
  }) => {
    await page.goto("/judges/demo/reconcile");
    await waitSettled(page);
    await expect(page.getByText(/shows no unpromoted observation/)).toBeVisible();
    for (const label of ["Asks before asserting", "Cabinet of found objects"]) {
      const group = page
        .locator("li", { has: page.getByRole("heading", { level: 4, name: label }) })
        .first();
      await expect(group.getByText("Not promoted to the public identity")).toBeVisible();
      await expect(group.getByText(/synthetic source observation/)).toBeVisible();
      await expect(group.getByText(/not any real person/)).toBeVisible();
    }
    const promoted = page
      .locator("li", { has: page.getByRole("heading", { level: 4, name: "Walks after dark" }) })
      .first();
    await expect(promoted.getByText("Promoted to the public identity")).toBeVisible();
    // The guest's public page really does not show the unpromoted observations.
    await page.goto("/judges/demo/people/mirror_guest");
    await waitSettled(page);
    await expect(page.getByText("Asks before asserting")).toHaveCount(0);
    await expect(page.getByText("Cabinet of found objects")).toHaveCount(0);
  });

  test("a portrait that fails to load becomes a labelled monogram, never a broken image", async ({
    page,
  }) => {
    await page.route("**/u/*/avatar", (route) => route.abort());
    await page.goto("/judges/demo/avatars");
    await waitSettled(page);
    await expect(page.getByRole("img", { name: "No portrait available" }).first()).toBeVisible({
      timeout: 15_000,
    });
    const broken = await page
      .locator("main img")
      .evaluateAll(
        (imgs) =>
          imgs.filter(
            (i) => (i as HTMLImageElement).complete && (i as HTMLImageElement).naturalWidth === 0,
          ).length,
      );
    expect(broken).toBe(0);
  });
});
