import { expect, test, type Page } from "@playwright/test";

/**
 * Reconciliation across two sources. Local stack only: real API, database and Next.js build, with
 * the Supabase Auth double. The "assistant replies" are TEST-AUTHORED JSON, not real output from
 * ChatGPT, Claude or Gemini, so this proves the mechanics, not real cross-provider quality.
 */
const PASSWORD = "correct-horse-1";
let counter = 0;
const email = () => `recon${Date.now()}${counter++}@example.test`;

interface Attr {
  id: string;
  label: string;
  value: string;
  kind?: "quote" | "observation" | "inference";
  category?: string;
  confidence?: number;
}

function reply(eid: string, provider: string, attrs: Attr[]): string {
  return JSON.stringify({
    schema_version: "1.0",
    source: { provider, generated_at: "2026-01-01T12:00:00Z", extraction_id: eid },
    attributes: attrs.map((a) => ({
      id: a.id,
      category: a.category ?? "interest",
      label: a.label,
      value: a.value,
      evidence: [{ provider, kind: a.kind ?? "observation", text: `Evidence for ${a.label} from ${provider}.` }],
      confidence: a.confidence ?? 0.7,
      status: "proposed",
      visibility: "private",
    })),
  });
}

async function signUpAndOnboard(page: Page, name: string) {
  await page.goto("/sign-up");
  await page.getByLabel("Email").fill(email());
  await page.getByLabel("Password").fill(PASSWORD);
  await page.getByRole("button", { name: "Create account" }).click();
  await expect(page).toHaveURL(/\/app\/onboarding$/);
  await page.getByLabel("Display name").fill(name);
  for (let i = 0; i < 3; i++) await page.getByRole("button", { name: "Continue" }).click();
  await page.getByRole("button", { name: "Save and continue" }).click();
  await expect(page).toHaveURL(/\/app\/summon$/);
}

async function bringBack(page: Page, provider: string, attrs: Attr[]): Promise<string> {
  await page.goto(`/app/summon/${provider}`);
  const prompt = await page.getByLabel(/Extraction prompt for/).inputValue();
  const eid = prompt.match(/"extraction_id": "([0-9a-f-]{36})"/)![1]!;
  await page.getByRole("link", { name: "I have the answer" }).click();
  await page.getByLabel(/The assistant's reply/).fill(reply(eid, provider, attrs));
  await page.getByRole("button", { name: "Read the reply" }).click();
  await expect(page).toHaveURL(new RegExp(`/app/review/${eid}$`));
  return eid;
}

const CLAUDE: Attr[] = [
  { id: "interest-folklore", label: "Folklore", value: "Likes reading folk tales.", kind: "quote", confidence: 0.8 },
  { id: "personality-trait-crowds", label: "Crowds", value: "Enjoys large crowds.", category: "personality_trait" },
  { id: "interest-chess", label: "Chess", value: "Plays chess most evenings." },
  { id: "interest-maps", label: "Maps", value: "Collects old maps.", kind: "inference", confidence: 0.4 },
];
const CHATGPT: Attr[] = [
  { id: "interest-folklore", label: "Folk tales", value: "Likes folk tales.", confidence: 0.6 },
  { id: "personality-trait-crowds", label: "Crowds", value: "Does not enjoy large crowds.", category: "personality_trait" },
  { id: "interest-chess", label: "Chess", value: "Studies endgame theory and annotated games." },
  { id: "goal-novel", label: "Write a novel", value: "Wants to finish a novel.", category: "goal" },
];

const card = (page: Page, title: string) => page.getByLabel(`Comparison: ${title}`);

test("compare two sources, decide every kind, and keep decisions honest", async ({ page, browser }) => {
  await signUpAndOnboard(page, "Ivy Iris");
  await page.goto("/app/reconcile");
  await expect(page.getByText("Nothing to compare yet")).toBeVisible();

  // One source: everything is unique and a second perspective is asked for.
  await bringBack(page, "claude", CLAUDE);
  await page.goto("/app/reconcile");
  await page.getByRole("button", { name: "Compare what I have" }).click();
  await expect(page.getByRole("heading", { name: "One source so far" })).toBeVisible();
  await expect(page.getByText(/Agreement needs a second perspective/)).toBeVisible();
  await expect(page.getByRole("region", { name: "Agreement" })).toHaveCount(0);

  // A second source makes the earlier comparison stale and hides it.
  await bringBack(page, "chatgpt", CHATGPT);
  await page.goto("/app/reconcile");
  await expect(page.getByRole("heading", { name: "Your discoveries have changed" })).toBeVisible();
  await expect(card(page, "Crowds")).toHaveCount(0);
  await page.getByRole("button", { name: "Compare again" }).click();

  const conflicts = page.getByRole("region", { name: "Conflicts" });
  const different = page.getByRole("region", { name: "Described differently" });
  const agreement = page.getByRole("region", { name: "Agreement" });
  const single = page.getByRole("region", { name: "Mentioned by one source" });
  await expect(conflicts.getByRole("heading", { name: "Crowds", level: 3 })).toBeVisible();
  await expect(different.getByRole("heading", { name: "Chess", level: 3 })).toBeVisible();
  await expect(agreement.getByRole("heading", { name: /Folk/, level: 3 })).toBeVisible();
  await expect(single.getByRole("heading", { name: "Maps", level: 3 })).toBeVisible();
  await expect(single.getByRole("heading", { name: "Write a novel", level: 3 })).toBeVisible();

  // Missing is not disagreement.
  await expect(card(page, "Maps")).toContainText("Not mentioned by ChatGPT. Silence is not disagreement.");
  await expect(card(page, "Maps")).toContainText("Only inferred");
  await expect(card(page, "Maps")).not.toContainText("Conflict");

  // Contradiction: nothing is chosen for the user; keyboard only.
  const crowds = card(page, "Crowds");
  await expect(crowds.getByRole("button", { name: "Accept selected" })).toBeDisabled();
  await crowds.getByRole("checkbox", { name: /Does not enjoy large crowds/ }).focus();
  await page.keyboard.press("Space");
  const accept = crowds.getByRole("button", { name: "Accept selected" });
  await expect(accept).toBeEnabled();
  await accept.focus();
  await page.keyboard.press("Enter");
  await expect(crowds).toContainText("You accepted ChatGPT's wording");
  await expect(crowds).toContainText("not yet part of an identity card");

  // Agreement: accept the proposed wording (the most confident source, verbatim).
  const folk = agreement.getByLabel(/Comparison: /);
  await expect(folk).toContainText("Likes reading folk tales.");
  await folk.getByRole("button", { name: "Accept this" }).click();
  await expect(folk).toContainText("You accepted Claude's wording");

  // Variation: keep both.
  const chess = card(page, "Chess");
  await chess.getByRole("checkbox").nth(0).check();
  await chess.getByRole("checkbox").nth(1).check();
  await chess.getByRole("button", { name: "Keep selected together" }).click();
  await expect(chess).toContainText("keep 2 statements together");

  // Edit, then defer, then reject.
  const maps = card(page, "Maps");
  await maps.getByRole("button", { name: "Write my own" }).click();
  await maps.getByLabel("Your description").fill("Collects maps of coastlines.");
  await maps.getByRole("button", { name: "Save my version" }).click();
  await expect(maps).toContainText("You wrote your own version");
  await maps.getByRole("button", { name: "Decide later" }).click();
  await expect(maps).toContainText("You are deciding later");
  const novel = card(page, "Write a novel");
  await novel.getByRole("button", { name: "Reject" }).click();
  await expect(novel).toContainText("You rejected this");

  // Decisions persist across reload; the source discoveries are untouched and still proposed.
  await page.reload();
  await expect(card(page, "Crowds")).toContainText("You accepted ChatGPT's wording");
  await expect(card(page, "Maps")).toContainText("You are deciding later");
  await expect(page.getByText(/to decide, .* decided, 1 for later/)).toBeVisible();
  const claudeReview = page.locator("a", { hasText: "Compare your assistants" });
  await page.goto("/app/review");
  await expect(claudeReview).toBeVisible();
  await page.getByRole("link", { name: "Open" }).first().click();
  await expect(page.getByText("Confirmed by you")).toHaveCount(0);

  // Rejecting a discovery makes the comparison stale; the rejection does not come back.
  await page.getByLabel("Discovery: Write a novel").or(page.getByLabel("Discovery: Maps")).first()
    .getByRole("button", { name: "Reject" }).click();
  await page.goto("/app/reconcile");
  await expect(page.getByRole("heading", { name: "Your discoveries have changed" })).toBeVisible();
  await page.getByRole("button", { name: "Compare again" }).click();
  await expect(page.getByRole("region", { name: "Conflicts" })).toBeVisible();
  await expect(card(page, "Crowds")).toContainText("You accepted ChatGPT's wording"); // unchanged group keeps its decision

  // Deleting an import removes it and its decisions from every later comparison.
  await page.goto("/app/review");
  await page.getByRole("heading", { name: "ChatGPT", level: 2 }).locator("xpath=ancestor::li").getByRole("button", { name: "Delete this import" }).click();
  await page.getByRole("button", { name: "Delete permanently" }).click();
  await page.goto("/app/reconcile");
  await expect(page.getByRole("heading", { name: "Your discoveries have changed" })).toBeVisible();
  await page.getByRole("button", { name: "Compare again" }).click();
  await expect(page.getByRole("heading", { name: "One source so far" })).toBeVisible();
  await expect(page.getByText("You accepted ChatGPT's wording")).toHaveCount(0);
  await expect(page.getByRole("region", { name: "Conflicts" })).toHaveCount(0);
  await expect(page.getByText("Does not enjoy large crowds.")).toHaveCount(0);

  // Another user sees nothing of this.
  const other = await browser.newContext();
  const otherPage = await other.newPage();
  await signUpAndOnboard(otherPage, "Jon Juniper");
  await otherPage.goto("/app/reconcile");
  await expect(otherPage.getByText("Nothing to compare yet")).toBeVisible();
  await other.close();
});

test("signed-out visitors cannot reach the comparison", async ({ page }) => {
  await page.goto("/app/reconcile");
  await expect(page).toHaveURL(/\/sign-in\?next=/);
});

test.describe("small screens", () => {
  test.use({ viewport: { width: 360, height: 740 } });
  test("the comparison does not overflow horizontally", async ({ page }) => {
    await signUpAndOnboard(page, "Kai Kestrel");
    await bringBack(page, "claude", CLAUDE);
    await bringBack(page, "chatgpt", CHATGPT);
    await page.goto("/app/reconcile");
    await page.getByRole("button", { name: "Compare what I have" }).click();
    await expect(page.getByRole("region", { name: "Conflicts" })).toBeVisible();
    const overflow = () =>
      page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(await overflow()).toBeLessThanOrEqual(0);
    await card(page, "Crowds").getByRole("button", { name: "Write my own" }).click();
    expect(await overflow()).toBeLessThanOrEqual(0);
    await page.screenshot({ path: "qa-output/m4-reconcile-360.png", fullPage: true });
  });
});
