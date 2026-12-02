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

test("a path step that needs sign-in leads to sign-in for a visitor", async ({ page }) => {
  await page.goto("/judges/impossible-idea");
  await page.getByRole("link", { name: "Open the discoveries" }).click();
  await expect(page).toHaveURL(/\/sign-in/);
});
