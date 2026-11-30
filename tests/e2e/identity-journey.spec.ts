import { expect, test, type Page } from "@playwright/test";

/** Local stack only: real API and database, fake Supabase Auth double. See playwright.config.ts. */
const PASSWORD = "correct-horse-1";
let counter = 0;
const email = (domain = "example.test") => `user${Date.now()}${counter++}@${domain}`;

async function signUp(page: Page, address: string) {
  await page.goto("/sign-up");
  await page.getByLabel("Email").fill(address);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Create account" }).click();
}

async function onboard(page: Page, name: string) {
  await expect(page).toHaveURL(/\/app\/onboarding$/);
  await page.getByLabel("Display name").fill(name);
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByLabel(/short introduction/i).fill("Collector of odd maps.");
  await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("button", { name: "Music" }).click();
  await page.getByRole("button", { name: "Travel" }).click();
  await page.getByRole("button", { name: "Continue" }).click();
  await expect(page.getByText("Private. Only you can see this.")).toBeVisible();
  await page.getByRole("button", { name: "Save and continue" }).click();
  await expect(page).toHaveURL(/\/app\/summon$/);
}

test("landing leads to sign-in", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("link", { name: "Enter the mirror" }).click();
  await expect(page).toHaveURL(/\/sign-in$/);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(/welcome back/i);
});

test("protected routes redirect signed-out visitors and remember where they were going", async ({
  page,
}) => {
  for (const path of ["/app", "/app/onboarding", "/app/summon", "/app/summon/claude"]) {
    await page.goto(path);
    await expect(page).toHaveURL(new RegExp(`/sign-in\\?next=${encodeURIComponent(path)}$`));
    await expect(page.getByLabel("Email")).toBeVisible();
  }
});

test("full journey: sign up, onboard, choose a provider, copy the prompt, sign out, sign back in", async ({
  page,
  context,
}) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  const address = email();
  await signUp(page, address);
  await onboard(page, "Ada Quill");

  // Provider selection requires no credentials and offers every provider.
  for (const name of ["ChatGPT", "Claude", "Gemini", "Generic JSON import"]) {
    await expect(page.getByRole("link", { name: new RegExp(name) })).toBeVisible();
  }
  await page.getByRole("link", { name: /Claude/ }).click();
  await expect(page).toHaveURL(/\/app\/summon\/claude$/);

  // Personalised prompt with identifiers, copied for real.
  const prompt = page.getByLabel("Extraction prompt for Claude");
  const text = await prompt.inputValue();
  expect(text).toContain("Ada Quill");
  expect(text).toContain("Collector of odd maps.");
  expect(text).toContain('"provider": "claude"');
  expect(text).toMatch(/"extraction_id": "[0-9a-f-]{36}"/);
  await page.getByRole("button", { name: "Copy prompt" }).click();
  await expect(page.getByRole("status")).toContainText("on your clipboard");
  const clipboard = await page.evaluate(() => navigator.clipboard.readText());
  expect(clipboard.replace(/\r\n/g, "\n")).toBe(text); // Windows clipboards use CRLF
  await expect(page.getByRole("link", { name: "I have the answer" })).toHaveAttribute(
    "href",
    "/app/summon/claude/import",
  );

  // The session survives a reload and a new tab in the same browser.
  await page.reload();
  await expect(page.getByLabel("Extraction prompt for Claude")).toBeVisible();
  const other = await context.newPage();
  await other.goto("/app");
  await expect(other.getByRole("heading", { level: 1 })).toHaveText("Ada Quill");
  await expect(other.getByText("Music, Travel")).toBeVisible();
  await other.close();

  // Sign out clears the session and returns to the landing page.
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/$/);
  await expect(page.getByRole("link", { name: "Sign in" }).first()).toBeAttached();
  await expect(page.getByRole("button", { name: "Sign out" })).toHaveCount(0);
  await page.goto("/app");
  await expect(page).toHaveURL(/\/sign-in\?next=%2Fapp$/);

  // Sign in again: onboarding is already done, so /app shows the saved profile.
  await page.getByLabel("Email").fill(address);
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page).toHaveURL(/\/app$/);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Ada Quill");
});

test("editing the profile after onboarding persists and returns to /app", async ({ page }) => {
  await signUp(page, email());
  await onboard(page, "First Name");
  await page.goto("/app");
  await page.getByRole("link", { name: "Edit profile" }).click();
  await expect(page.getByLabel("Display name")).toHaveValue("First Name");
  await page.getByLabel("Display name").fill("Second Name");
  for (let i = 0; i < 3; i++) await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("button", { name: "Save and continue" }).click();
  await expect(page).toHaveURL(/\/app$/);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("Second Name");
});

test("users only ever see their own profile", async ({ browser }) => {
  const make = async (name: string) => {
    const context = await browser.newContext();
    const page = await context.newPage();
    await signUp(page, email());
    await onboard(page, name);
    return { context, page };
  };
  const a = await make("Alice Ash");
  const b = await make("Bob Birch");
  await a.page.goto("/app");
  await b.page.goto("/app");
  await expect(a.page.getByRole("heading", { level: 1 })).toHaveText("Alice Ash");
  await expect(b.page.getByRole("heading", { level: 1 })).toHaveText("Bob Birch");
  await expect(a.page.getByText("Bob Birch")).toHaveCount(0);
  await a.context.close();
  await b.context.close();
});

test("wrong password shows a plain error and stays signed out", async ({ page }) => {
  const address = email();
  await signUp(page, address);
  await expect(page).toHaveURL(/\/app\/onboarding$/);
  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL(/\/$/);
  await page.goto("/sign-in");
  await page.getByLabel("Email").fill(address);
  await page.getByLabel("Password").fill("not-the-password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.locator("form [role=alert]")).toHaveText("That email and password do not match.");
  await expect(page).toHaveURL(/\/sign-in$/);
});

test("sign-up that needs email confirmation is honest and does not sign in", async ({ page }) => {
  await signUp(page, email("confirm.test"));
  await expect(page.getByRole("heading", { name: "Check your email" })).toBeVisible();
  await expect(page.getByText(/not signed in yet/i)).toBeVisible();
  await page.goto("/app");
  await expect(page).toHaveURL(/\/sign-in/);
});

test("unknown provider is a not-found page, not an invented prompt", async ({ page }) => {
  await signUp(page, email());
  await onboard(page, "Pat Pine");
  await page.goto("/app/summon/not-a-provider");
  await expect(page.getByText("This reflection does not exist")).toBeVisible();
  await expect(page.getByLabel(/Extraction prompt/)).toHaveCount(0);
});

test("a tampered session cookie cannot reach protected pages", async ({ page, context }) => {
  await signUp(page, email());
  await expect(page).toHaveURL(/\/app\/onboarding$/);
  const cookies = await context.cookies();
  const auth = cookies.filter((c) => c.name.startsWith("sb-"));
  expect(auth.length).toBeGreaterThan(0);
  await context.clearCookies();
  await context.addCookies(auth.map((c) => ({ ...c, value: c.value.slice(0, -12) + "AAAAAAAAAAAA" })));
  await page.goto("/app");
  await expect(page).toHaveURL(/\/sign-in/);
});

test.describe("reduced motion", () => {
  test.use({ reducedMotion: "reduce" });
  test("entrance animations are disabled", async ({ page }) => {
    await page.goto("/sign-in");
    const name = await page
      .locator(".untold-rise")
      .first()
      .evaluate((el) => getComputedStyle(el).animationName);
    expect(name).toBe("none");
  });
});

test("the browser never receives server-only configuration", async ({ page }) => {
  await page.goto("/sign-in");
  const html = await page.content();
  expect(html).not.toMatch(/service_role|SERVICE_ROLE|DATABASE_URL/);
});
