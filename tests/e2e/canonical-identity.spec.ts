import { expect, test, type Page } from "@playwright/test";

/**
 * The canonical identity journey (spec 05). Local stack only: real API, database and Next.js
 * build, with the Supabase Auth double. The assistant replies are TEST-AUTHORED JSON, not real
 * output from ChatGPT, Claude or Gemini, so this proves the mechanics, not real cross-provider
 * quality.
 */
const PASSWORD = "correct-horse-1";
let counter = 0;
const email = () => `ident${Date.now()}${counter++}@example.test`;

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
      evidence: [
        { provider, kind: a.kind ?? "observation", text: `Evidence for ${a.label} from ${provider}.` },
      ],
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
  { id: "interest-maps", label: "Maps", value: "Collects old maps.", kind: "inference", confidence: 0.4 },
];
const CHATGPT: Attr[] = [
  { id: "interest-folklore", label: "Folk tales", value: "Likes folk tales.", confidence: 0.6 },
  { id: "personality-trait-crowds", label: "Crowds", value: "Does not enjoy large crowds.", category: "personality_trait" },
];

const card = (page: Page, title: string) => page.getByLabel(`Comparison: ${title}`);
const identityCard = (page: Page, title: string) => page.getByLabel(`Identity: ${title}`);

test("from decision to a versioned identity, with provenance and privacy intact", async ({ page }) => {
  test.setTimeout(180_000);
  await signUpAndOnboard(page, "Ivy Iris");

  // Nothing is in the identity until the user puts it there.
  await page.goto("/app/identity");
  await expect(page.getByText("Nothing kept yet")).toBeVisible();
  await expect(page.getByText(/everything starts private/)).toBeVisible();

  const claudeEid = await bringBack(page, "claude", CLAUDE);
  await bringBack(page, "chatgpt", CHATGPT);
  await page.goto("/app/reconcile");
  await page.getByRole("button", { name: "Compare what I have" }).click();
  await expect(page.getByRole("heading", { name: "Crowds", level: 3 })).toBeVisible();

  // A decision alone does not change the identity.
  const folk = page.locator("[aria-label^='Comparison: Folk']");
  await folk.getByRole("button", { name: "Accept this" }).click();
  await expect(folk).toContainText("You accepted");
  await page.goto("/app/identity");
  await expect(page.getByText("Nothing kept yet")).toBeVisible();

  // Explicit second step, with a confirmation, promotes it.
  await page.goto("/app/reconcile");
  await folk.getByRole("button", { name: "Add to my identity…" }).click();
  await expect(folk).toContainText("It starts private");
  await folk.getByRole("button", { name: "Yes, add it" }).click();
  await expect(folk).toContainText("This is in your identity");
  await expect(folk.getByRole("button", { name: /Add to my identity/ })).toHaveCount(0);

  // A contradiction is promoted only as the user resolved it.
  const crowds = card(page, "Crowds");
  await crowds.getByRole("checkbox", { name: /Does not enjoy large crowds/ }).check();
  await crowds.getByRole("button", { name: "Accept selected" }).click();
  await expect(crowds).toContainText("You accepted");
  await crowds.getByRole("button", { name: "Add to my identity…" }).click();
  await crowds.getByRole("button", { name: "Yes, add it" }).click();
  await expect(crowds).toContainText("This is in your identity");

  // The unique, inferred observation too, so a rejected source can be shown later.
  await card(page, "Maps").getByRole("button", { name: "Accept this" }).click();
  await expect(card(page, "Maps")).toContainText("You accepted");
  await card(page, "Maps").getByRole("button", { name: "Add to my identity…" }).click();
  await card(page, "Maps").getByRole("button", { name: "Yes, add it" }).click();
  await expect(card(page, "Maps")).toContainText("This is in your identity");

  // The identity page: separated sections, visibility as a word, basis, support.
  await page.goto("/app/identity");
  const fromAssistants = page.getByRole("region", { name: "From your assistants" });
  await expect(fromAssistants.getByRole("heading", { level: 3 })).toHaveCount(3);
  await expect(identityCard(page, "Crowds")).toContainText("Does not enjoy large crowds.");
  await expect(identityCard(page, "Crowds")).not.toContainText("Enjoys large crowds.");
  await expect(identityCard(page, "Maps")).toContainText("Inferred");
  for (const c of await fromAssistants.getByRole("listitem").all()) {
    await expect(c).toContainText("Private");
  }
  await expect(page.getByRole("region", { name: "Written by you" })).toHaveCount(0);

  // Inspect: evidence per contributing source, explicit versus inferred.
  await page.getByRole("link", { name: /^Inspect Folk/ }).click();
  await expect(page.getByRole("heading", { name: "Where this came from" })).toBeVisible();
  await expect(page.getByText("Evidence for Folklore from claude.")).toBeVisible();
  await expect(page.getByText("Evidence for Folk tales from chatgpt.")).toBeVisible();
  await expect(page.getByText("Added from a comparison")).toBeVisible();

  // Edit: the original is kept and the history shows it.
  await page.getByLabel("Description").fill("Reads folk tales every winter.");
  await page.getByRole("button", { name: "Save wording" }).click();
  await expect(page.getByText("Edited by you").first()).toBeVisible();
  await expect(page.getByText("Wording changed")).toBeVisible();
  await expect(page.getByText(/Before: .*Likes/)).toBeVisible();

  // Public needs a confirmation that names the attribute. Backing out changes nothing.
  await page.getByRole("button", { name: "Make public…" }).click();
  await expect(page.getByRole("group", { name: /Confirm making .* public/ })).toBeVisible();
  await page.getByRole("button", { name: "Keep it private" }).click();
  await expect(page.getByText("Private").first()).toBeVisible();
  await page.getByRole("button", { name: "Make public…" }).click();
  await page.getByRole("button", { name: /^Yes, make .* public$/ }).click();
  await expect(page.getByText("Public", { exact: true }).first()).toBeVisible();
  await expect(page.getByText("This is eligible for your public profile.")).toBeVisible();
  // Editing public wording sends it back to private.
  await page.getByLabel("Description").fill("Reads folk tales all year.");
  await page.getByRole("button", { name: "Save wording" }).click();
  await expect(page.getByText("Private", { exact: true }).first()).toBeVisible();
  await expect(page.getByRole("button", { name: "Make public…" })).toBeVisible();

  // Write your own statement.
  await page.goto("/app/identity");
  const form = page.getByRole("form", { name: "Write your own" });
  await form.getByLabel("Label").fill("Night walks");
  await form.getByLabel("Description").fill("Walks at night to think.");
  await form.getByRole("button", { name: "Add to my identity" }).click();
  const mine = page.getByRole("region", { name: "Written by you" });
  await expect(mine.getByRole("heading", { name: "Night walks", level: 3 })).toBeVisible();
  await expect(identityCard(page, "Night walks")).toContainText("Private");
  await expect(identityCard(page, "Night walks")).not.toContainText("confidence");
  // The platform does not keep sensitive statements.
  await form.getByLabel("Label").fill("Faith");
  await form.getByLabel("Description").fill("Prays every morning.");
  await form.getByRole("button", { name: "Add to my identity" }).click();
  await expect(form.getByRole("alert")).toContainText("does not keep");

  // A rejected source withdraws support but never removes the user's statement.
  await page.goto(`/app/review/${claudeEid}`);
  await page.locator("[aria-label='Discovery: Maps']").getByRole("button", { name: "Reject" }).click();
  await expect(page.locator("[aria-label='Discovery: Maps']")).toContainText("Rejected by you");
  await page.goto("/app/identity");
  await expect(identityCard(page, "Maps")).toContainText("A source was rejected by you");
  await page.getByRole("link", { name: "Inspect Maps" }).click();
  await expect(page.getByText("You rejected this source")).toBeVisible();
  await expect(page.getByRole("button", { name: "Make public…" })).toHaveCount(0);

  // Remove and restore (restored statements come back private).
  await page.getByRole("button", { name: "Remove…" }).click();
  await page.getByRole("button", { name: /^Yes, remove/ }).click();
  await expect(page.getByRole("heading", { name: "Removed", level: 2 })).toBeVisible();
  await page.goto("/app/identity");
  await expect(identityCard(page, "Maps")).toHaveCount(0);
  await page.getByRole("link", { name: "Maps" }).click();
  await page.getByRole("button", { name: "Restore" }).click();
  await expect(page.getByRole("button", { name: "Save wording" })).toBeVisible();

  // Versions: save, unchanged, change, view history.
  await page.goto("/app/identity/versions");
  await expect(page.getByText("No versions saved yet.")).toBeVisible();
  await page.getByRole("button", { name: "Save this version" }).click();
  await expect(page.getByText("Version saved.")).toBeVisible();
  await expect(page.getByRole("link", { name: "Version 1" })).toBeVisible();
  await page.getByRole("button", { name: "Save this version" }).click();
  await expect(page.getByText("Nothing has changed since your last saved version.")).toBeVisible();
  await page.getByRole("link", { name: "Version 1" }).click();
  await expect(page.getByRole("heading", { name: "Version 1", level: 1 })).toBeVisible();
  await expect(page.getByText("Night walks")).toBeVisible();
  await expect(page.getByText(/Evidence for/)).toHaveCount(0);
  await page.goto("/app/identity/versions");
  await expect(page.getByText("Wording changed").first()).toBeVisible();
  await expect(page.getByText("Restored").first()).toBeVisible();

  // Another user sees none of it.
  const other = await page.context().browser()!.newContext({ baseURL: "http://127.0.0.1:3010" });
  const p2 = await other.newPage();
  await signUpAndOnboard(p2, "Other Person");
  await p2.goto("/app/identity");
  await expect(p2.getByText("Nothing kept yet")).toBeVisible();
  await expect(p2.getByText("Night walks")).toHaveCount(0);
  await other.close();
});
