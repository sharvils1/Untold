import { expect, test } from "@playwright/test";

const SLUGS = [
  "impossible-idea",
  "haunted-experience",
  "find-your-people",
  "behind-the-mirror",
  "simplicity-by-design",
  "under-the-hood",
];

async function noHorizontalOverflow(page: import("@playwright/test").Page) {
  const overflow = await page.evaluate(
    () => document.documentElement.scrollWidth - document.documentElement.clientWidth,
  );
  expect(overflow).toBeLessThanOrEqual(0);
}

for (const [name, size] of [
  ["desktop", { width: 1280, height: 800 }],
  ["mobile", { width: 375, height: 740 }],
] as const) {
  test(`judge landing and six paths work on ${name}`, async ({ page }) => {
    await page.setViewportSize(size);
    await page.goto("/judges");
    await expect(page.getByRole("heading", { level: 1 })).toContainText("guest of the mirror");
    await expect(page.getByRole("link", { name: "Enter the full product" })).toHaveAttribute(
      "href",
      "/sign-in",
    );
    await noHorizontalOverflow(page);
    for (const slug of SLUGS) {
      await page.goto(`/judges/${slug}`);
      await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
      await noHorizontalOverflow(page);
    }
    expect((await page.goto("/judges/unknown"))?.status()).toBe(404);
  });
}

test("a path step opens the public demo for a visitor, with no sign-in", async ({ page }) => {
  await page.goto("/judges/impossible-idea");
  await page.getByRole("link", { name: "Open the sources" }).click();
  await expect(page).toHaveURL(/\/judges\/demo\/reconcile\?path=impossible-idea#sources$/);
  await expect(page.getByRole("heading", { name: "Two synthetic sources" })).toBeVisible();
  await expect(page.getByRole("note").first()).toContainText(/fictional/i);
});

test("the demo stays honest when the server has not been seeded", async ({ page }) => {
  // This stack is deliberately empty: no community exists, so nothing may be invented.
  await page.goto("/judges/demo/discover?path=find-your-people");
  await expect(page.getByRole("status")).toContainText("not here yet");
  await expect(page.getByText("Demo profile")).toHaveCount(0);
  await page.goto("/judges/demo/avatars");
  await expect(page.locator("main img")).toHaveCount(0);
  await expect(page.getByRole("status")).toBeVisible();
  await page.goto("/judges/demo/people/mira_vale");
  await expect(page.getByRole("status")).toContainText("not here yet");
});

test("unknown demo pages are real 404s and the demo front door opens the discoveries", async ({
  page,
}) => {
  expect((await page.goto("/judges/demo/people/ghostwriter"))?.status()).toBe(404);
  await page.goto("/judges/demo");
  await expect(page).toHaveURL(/\/judges\/demo\/discover$/);
});
