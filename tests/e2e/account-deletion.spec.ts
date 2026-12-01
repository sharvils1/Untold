import { expect, test } from "@playwright/test";
import { mkdirSync } from "node:fs";
import { resolve } from "node:path";

/**
 * Real-browser account deletion: Microsoft Edge, the real Next.js build, the real UNTOLD API (using
 * the real SupabaseAuthAdmin client) and a Supabase Auth test double. NOT real Supabase: live
 * verification of the admin API call is pending.
 */
const PASSWORD = "correct-horse-1";
const SHOTS = resolve(__dirname, "../../docs/kiro-usage/screenshots/final-qa");
mkdirSync(SHOTS, { recursive: true });
test.use({ actionTimeout: 15_000 });

test("a user deletes their account, their public page disappears and they cannot sign in again", async ({
  page,
  request,
}) => {
  const email = `leaver${Date.now()}@example.test`;
  const handle = `leaver${Date.now() % 100000}`;
  await page.goto("/sign-up");
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page).toHaveURL(/\/app\/onboarding$/);
  await page.getByLabel("Display name").fill("Leaver");
  for (let i = 0; i < 3; i++) await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("button", { name: "Save and continue" }).click();

  // Publish a page so there is something public to remove.
  await page.goto("/app/identity");
  const form = page.getByRole("form", { name: "Write your own" });
  await form.getByLabel("Label").fill("Night walks");
  await form.getByLabel("Description").fill("Walks at night to think.");
  await form.getByRole("button", { name: "Add to my identity" }).click();
  await page.goto("/app/publish");
  await page.getByLabel("Your public address").fill(handle);
  await page.getByRole("button", { name: "Claim this handle" }).click();
  await page.getByLabel(/Show my display name/).check();
  await page.getByRole("button", { name: "Preview what visitors will see" }).click();
  await page.getByLabel(/publish exactly this/i).check();
  await page.getByRole("button", { name: "Publish", exact: true }).click();
  await expect(page.getByText("Your page is public.")).toBeVisible();
  expect((await request.get(`/u/${handle}`)).status()).toBe(200);

  await page.goto("/app/account");
  await expect(page.getByRole("heading", { level: 1, name: "Delete your account" })).toBeVisible();
  await page.screenshot({ path: resolve(SHOTS, "account-1280.png") });
  await page.getByRole("button", { name: /Delete my account/ }).click();
  const confirm = page.getByRole("button", { name: "Delete my account permanently" });
  await expect(confirm).toBeDisabled();
  await page.getByLabel(/Type/).fill("delete my account");
  await expect(confirm).toBeDisabled();
  await page.getByLabel(/Type/).fill("DELETE MY ACCOUNT");
  await page.screenshot({ path: resolve(SHOTS, "account-confirm-1280.png") });
  await confirm.click();
  await expect(page).toHaveURL(/\/goodbye$/);
  await expect(page.getByText("Your account is deleted")).toBeVisible();
  await page.screenshot({ path: resolve(SHOTS, "account-deleted-1280.png") });

  // Gone: the page is a real 404, the app needs sign-in, and the credentials no longer work.
  expect((await request.get(`/u/${handle}`)).status()).toBe(404);
  await page.goto("/app");
  await expect(page).toHaveURL(/\/sign-in/);
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/sign-in/);
  await expect(page.getByText("That email and password do not match.")).toBeVisible();
});
