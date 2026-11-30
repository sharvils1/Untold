import { expect, test, type Page } from "@playwright/test";

/**
 * Extraction import and review. Local stack only: real API, database and Next.js build, with the
 * Supabase Auth double. The "assistant replies" below are TEST-AUTHORED JSON, not real output from
 * ChatGPT, Claude or Gemini.
 */
const PASSWORD = "correct-horse-1";
let counter = 0;
const email = () => `import${Date.now()}${counter++}@example.test`;

interface Attr {
  id: string;
  label: string;
  value: string;
  kind?: "quote" | "observation" | "inference";
  category?: string;
  confidence?: number;
}

function reply(
  eid: string,
  provider: string,
  attrs: Attr[],
  opts: { chunk?: [number, number]; unknowns?: string[]; fenced?: boolean } = {},
): string {
  const doc = {
    schema_version: "1.0",
    source: {
      provider,
      generated_at: "2026-01-01T12:00:00Z",
      extraction_id: eid,
      ...(opts.chunk ? { chunk: { index: opts.chunk[0], total: opts.chunk[1] } } : {}),
    },
    ...(opts.unknowns ? { unknowns: opts.unknowns } : {}),
    attributes: attrs.map((a) => ({
      id: a.id,
      category: a.category ?? "interest",
      label: a.label,
      value: a.value,
      evidence: [{ provider, kind: a.kind ?? "observation", text: `Evidence for ${a.label}.` }],
      confidence: a.confidence ?? 0.7,
      status: "proposed",
      visibility: "private",
    })),
  };
  const json = JSON.stringify(doc, null, 2);
  return opts.fenced ? `Here you go!\n\`\`\`json\n${json}\n\`\`\`\nAnything else?` : json;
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

/** Opens the provider's prompt page, reads the issued extraction id, moves to the import page. */
async function startExtraction(page: Page, provider: string): Promise<string> {
  await page.goto(`/app/summon/${provider}`);
  const prompt = await page.getByLabel(/Extraction prompt for/).inputValue();
  const match = prompt.match(/"extraction_id": "([0-9a-f-]{36})"/);
  expect(match).not.toBeNull();
  await page.getByRole("link", { name: "I have the answer" }).click();
  await expect(page).toHaveURL(new RegExp(`/app/summon/${provider}/import$`));
  return match![1]!;
}

const box = (page: Page) => page.getByLabel(/The assistant's reply/);
async function paste(page: Page, text: string) {
  await box(page).fill(text);
  await page.getByRole("button", { name: "Read the reply" }).click();
}

test("paste, validate, chunk, review, decide, and keep decisions", async ({ page, browser }) => {
  await signUpAndOnboard(page, "Ada Quill");
  const eid = await startExtraction(page, "claude");
  const alert = page.locator("main [role=alert]");

  // Useful errors, and the pasted text stays in the box.
  await paste(page, "I could not find anything, sorry.");
  await expect(alert).toContainText("No JSON object was found");
  await expect(box(page)).toHaveValue("I could not find anything, sorry.");

  await paste(page, reply(eid, "claude", [{ id: "interest-a", label: "A", value: "v", confidence: 2 }]));
  await expect(alert).toContainText("does not match the UNTOLD format");
  await expect(alert).toContainText("Discovery 1, confidence must be at most 1");

  await paste(page, reply(eid, "claude", [{ id: "interest-a", label: "A", value: "key sk-abcdefghijklmnopqrstuvwxyz1234" }]));
  await expect(alert).toContainText("looks like it contains a credential");
  await expect(alert).not.toContainText("sk-abcdefghijklmnop");

  await paste(page, reply("00000000-0000-4000-8000-000000000000", "claude", []));
  await expect(alert).toContainText("did not issue to you");

  // Chunked reply arriving out of order: part 2 first.
  await paste(
    page,
    reply(
      eid,
      "claude",
      [
        { id: "communication-style-direct", label: "Direct communicator", value: "States conclusions first.", kind: "inference", category: "communication_style", confidence: 0.5 },
        { id: "goal-novel", label: "Write a novel", value: "Wants to finish a first novel.", kind: "quote", category: "goal" },
      ],
      { chunk: [2, 2], unknowns: ["Preferred working hours."], fenced: true },
    ),
  );
  await expect(page.getByRole("heading", { name: "More parts to come" })).toBeVisible();
  await expect(page.getByText("Part 1 of 2: missing")).toBeVisible();
  await expect(page.getByText("Part 2 of 2: received")).toBeVisible();
  await expect(box(page)).toHaveValue("");

  // Partial review is clearly marked incomplete.
  await page.getByRole("link", { name: "Review what has arrived" }).click();
  await expect(page.getByRole("heading", { name: "This reply is incomplete" })).toBeVisible();
  await expect(page.getByText(/Part 1 of 2 has not been pasted yet/)).toBeVisible();
  await expect(page.getByText(/last part, which has not arrived yet|Preferred working hours/)).toBeVisible();

  // Finish with part 1: lands on the complete review.
  await page.getByRole("link", { name: "Paste the next part" }).click();
  await paste(page, reply(eid, "claude", [{ id: "interest-folklore", label: "Folklore", value: "Likes folk tales.", kind: "quote" }], { chunk: [1, 2] }));
  await expect(page).toHaveURL(new RegExp(`/app/review/${eid}$`));
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("What Claude saw");
  await expect(page.getByRole("heading", { name: "This reply is incomplete" })).toHaveCount(0);

  // Distinctions: stated vs inferred vs unknown.
  const stated = page.getByRole("region", { name: "Stated", exact: true });
  const inferred = page.getByRole("region", { name: "Inferred", exact: true });
  await expect(stated.getByRole("heading", { name: "Folklore" })).toBeVisible();
  await expect(stated.getByRole("heading", { name: "Write a novel" })).toBeVisible();
  await expect(inferred.getByRole("heading", { name: "Direct communicator" })).toBeVisible();
  await expect(inferred.getByText(/Not a confirmed fact/)).toBeVisible();
  await expect(page.getByRole("region", { name: "Unknown or missing" })).toContainText("Preferred working hours.");
  await expect(page.getByRole("region", { name: "Conflicting statements" })).toHaveCount(0);

  // Provenance is available.
  const novel = page.getByRole("article", { name: "Discovery: Write a novel" }).or(page.locator("[aria-label='Discovery: Write a novel']"));
  await novel.getByText("Where this came from").click();
  await expect(novel).toContainText("part 2 of 2");
  await expect(novel).toContainText("Evidence for Write a novel.");

  // Keyboard: confirm with Enter. Inferred stays labelled inferred after confirmation.
  const direct = page.locator("[aria-label='Discovery: Direct communicator']");
  await direct.getByRole("button", { name: "Confirm" }).focus();
  await page.keyboard.press("Enter");
  await expect(direct).toContainText("Confirmed by you");
  await expect(inferred.getByRole("heading", { name: "Direct communicator" })).toBeVisible();

  // Edit keeps the original; reject keeps it visible.
  const folklore = page.locator("[aria-label='Discovery: Folklore']");
  await folklore.getByRole("button", { name: "Edit" }).click();
  await folklore.getByLabel("Label").fill("Fairy tales");
  await folklore.getByRole("button", { name: "Save edit" }).click();
  const edited = page.locator("[aria-label='Discovery: Fairy tales']");
  await expect(edited).toContainText("Edited by you");
  await edited.getByText("Where this came from").click();
  await expect(edited).toContainText("Originally proposed as");
  await novel.getByRole("button", { name: "Reject" }).click();
  await expect(novel).toContainText("Rejected by you");

  // Decisions persist across a reload; rejection can be undone.
  await page.reload();
  await expect(page.locator("[aria-label='Discovery: Direct communicator']")).toContainText("Confirmed by you");
  await expect(page.locator("[aria-label='Discovery: Fairy tales']")).toContainText("Edited by you");
  await expect(page.locator("[aria-label='Discovery: Write a novel']")).toContainText("Rejected by you");
  await page.locator("[aria-label='Discovery: Write a novel']").getByRole("button", { name: "Restore and confirm" }).click();
  await expect(page.locator("[aria-label='Discovery: Write a novel']")).toContainText("Confirmed by you");

  // Retrying an identical part adds nothing and says so.
  await page.goto("/app/summon/claude/import");
  await paste(page, reply(eid, "claude", [{ id: "interest-folklore", label: "Folklore", value: "Likes folk tales.", kind: "quote" }], { chunk: [1, 2] }));
  await expect(page.getByRole("heading", { name: "You already pasted this part" })).toBeVisible();
  await page.getByRole("link", { name: "Open your reflection" }).click();
  await expect(page.locator("[aria-label='Discovery: Fairy tales']")).toBeVisible(); // not duplicated or reset
  await expect(page.getByRole("heading", { name: "Folklore", exact: true })).toHaveCount(0);

  // A different part 1 is refused rather than replacing the first.
  await page.goto("/app/summon/claude/import");
  await paste(page, reply(eid, "claude", [{ id: "interest-other", label: "Other", value: "Different." }], { chunk: [1, 2] }));
  await expect(page.locator("main [role=alert]")).toContainText("already imported with different content");

  // The home page and index list it.
  await page.goto("/app/review");
  await expect(page.getByRole("heading", { name: "Claude", level: 2 })).toBeVisible();

  // Someone else cannot open it.
  const other = await browser.newContext();
  const otherPage = await other.newPage();
  await signUpAndOnboard(otherPage, "Bob Birch");
  await otherPage.goto(`/app/review/${eid}`);
  await expect(otherPage.getByText("This reflection does not exist")).toBeVisible();
  await otherPage.goto("/app/review");
  await expect(otherPage.getByText("Nothing has been brought back yet")).toBeVisible();
  await other.close();
});

test("conflicting statements are shown together with their evidence", async ({ page }) => {
  await signUpAndOnboard(page, "Cy Cedar");
  const eid = await startExtraction(page, "gemini");
  const style = (value: string) => [{ id: "communication-style", label: "Communication style", value, kind: "observation" as const, category: "communication_style" }];
  await paste(page, reply(eid, "gemini", style("Direct and brief."), { chunk: [1, 2] }));
  await expect(page.getByText("Part 2 of 2: missing")).toBeVisible();
  await paste(page, reply(eid, "gemini", style("Careful and indirect."), { chunk: [2, 2] }));
  await expect(page).toHaveURL(new RegExp(`/app/review/${eid}$`));
  const conflicts = page.getByRole("region", { name: "Conflicting statements" });
  await expect(conflicts.getByRole("heading", { level: 3 })).toHaveCount(2);
  await expect(conflicts).toContainText("Direct and brief.");
  await expect(conflicts).toContainText("Careful and indirect.");
  await expect(conflicts.getByText("Conflicts with another statement")).toHaveCount(2);
});

test("a response for the wrong provider is refused plainly", async ({ page }) => {
  await signUpAndOnboard(page, "Di Dune");
  const eid = await startExtraction(page, "chatgpt");
  await paste(page, reply(eid, "claude", [{ id: "interest-a", label: "A", value: "v" }]));
  await expect(page.locator("main [role=alert]")).toContainText("importing for chatgpt");
});

test("sensitive attributes are left out and reported, other discoveries are kept", async ({ page }) => {
  await signUpAndOnboard(page, "Ed Elm");
  const eid = await startExtraction(page, "generic_json");
  await paste(
    page,
    reply(eid, "generic_json", [
      { id: "interest-maps", label: "Maps", value: "Collects old maps." },
      { id: "trait-faith", label: "Faith", value: "Attends church every week." },
    ]),
  );
  await expect(page.getByRole("heading", { name: "The reply is complete" })).toBeVisible();
  await expect(page.getByText(/trait-faith: Left out/)).toBeVisible();
  await page.getByRole("link", { name: "Open your reflection" }).click();
  await expect(page.getByRole("heading", { name: "Maps" })).toBeVisible();
  await expect(page.getByText("church")).toHaveCount(0);
});

test("signed-out visitors cannot reach import or review", async ({ page }) => {
  for (const path of ["/app/summon/claude/import", "/app/review", "/app/review/11111111-2222-4333-8444-555555555555"]) {
    await page.goto(path);
    await expect(page).toHaveURL(/\/sign-in\?next=/);
  }
});

test.describe("small screens", () => {
  test.use({ viewport: { width: 360, height: 740 } });
  test("import and review do not overflow horizontally", async ({ page }) => {
    await signUpAndOnboard(page, "Fay Fern");
    const eid = await startExtraction(page, "claude");
    const overflow = () =>
      page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(await overflow()).toBeLessThanOrEqual(0);
    await page.screenshot({ path: "qa-output/m2-import-360.png", fullPage: true });
    await paste(
      page,
      reply(eid, "claude", [
        { id: "interest-a", label: "A fairly long label to test wrapping on narrow screens", value: "A long description ".repeat(8), kind: "quote" },
        { id: "style-b", label: "B", value: "Inferred thing.", kind: "inference", category: "communication_style" },
      ], { unknowns: ["Something unknown."] }),
    );
    await expect(page).toHaveURL(new RegExp(`/app/review/${eid}$`));
    await expect(page.getByRole("heading", { level: 1, name: "What Claude saw" })).toBeVisible();
    await expect(page.getByRole("region", { name: "Unknown or missing" })).toBeVisible();
    expect(await overflow()).toBeLessThanOrEqual(0);
    await page.screenshot({ path: "qa-output/m2-review-360.png", fullPage: true });
    await page.getByText("Where this came from").first().click();
    expect(await overflow()).toBeLessThanOrEqual(0);
  });
});
test("deleting an import is permanent, keyboard operable and leaves other imports intact", async ({ page, browser }) => {
  await signUpAndOnboard(page, "Gus Gale");
  const keepId = await startExtraction(page, "claude");
  await paste(page, reply(keepId, "claude", [
    { id: "interest-a", label: "Alpha", value: "Keeps this." },
    { id: "interest-b", label: "Beta", value: "Rejects this." },
  ]));
  await expect(page).toHaveURL(new RegExp(`/app/review/${keepId}$`));
  await page.locator("[aria-label='Discovery: Beta']").getByRole("button", { name: "Reject" }).click();
  await expect(page.locator("[aria-label='Discovery: Beta']")).toContainText("Rejected by you");

  const goneId = await startExtraction(page, "gemini");
  await paste(page, reply(goneId, "gemini", [{ id: "interest-c", label: "Gamma", value: "Will be deleted." }]));
  await expect(page).toHaveURL(new RegExp(`/app/review/${goneId}$`));

  // Keyboard only: open, cancel with Escape, open again, confirm with Enter.
  const opener = page.getByRole("button", { name: "Delete this import" });
  await opener.focus();
  await page.keyboard.press("Enter");
  await expect(page.getByText(/permanently deletes this Gemini import/)).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(opener).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("button", { name: "Delete permanently" })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/app\/review$/);

  // Gone from the list and from its direct URL; the other import is intact, rejection included.
  await expect(page.getByRole("heading", { name: "Gemini", level: 2 })).toHaveCount(0);
  await expect(page.getByRole("heading", { name: "Claude", level: 2 })).toBeVisible();
  await page.goto(`/app/review/${goneId}`);
  await expect(page.getByText("This reflection does not exist")).toBeVisible();
  await page.goto(`/app/review/${keepId}`);
  await expect(page.locator("[aria-label='Discovery: Beta']")).toContainText("Rejected by you");
  await page.locator("[aria-label='Discovery: Beta']").getByText("Where this came from").click();
  await expect(page.locator("[aria-label='Discovery: Beta']")).toContainText("Evidence for Beta.");

  // The deleted extraction cannot be pasted back.
  await page.goto("/app/summon/gemini/import");
  await paste(page, reply(goneId, "gemini", [{ id: "interest-c", label: "Gamma", value: "Will be deleted." }]));
  await expect(page.locator("main [role=alert]")).toContainText("did not issue to you");

  // Delete from the list too, then the empty state returns.
  await page.goto("/app/review");
  await page.getByRole("button", { name: "Delete this import" }).click();
  await page.getByRole("button", { name: "Delete permanently" }).click();
  await expect(page.getByText("Nothing has been brought back yet")).toBeVisible();
});

test.describe("deleting on small screens", () => {
  test.use({ viewport: { width: 360, height: 740 } });
  test("the confirmation does not overflow", async ({ page }) => {
    await signUpAndOnboard(page, "Hal Holt");
    const eid = await startExtraction(page, "chatgpt");
    await paste(page, reply(eid, "chatgpt", [{ id: "interest-a", label: "A", value: "v" }]));
    await expect(page).toHaveURL(new RegExp(`/app/review/${eid}$`));
    await page.getByRole("button", { name: "Delete this import" }).click();
    const overflow = await page.evaluate(() => document.documentElement.scrollWidth - document.documentElement.clientWidth);
    expect(overflow).toBeLessThanOrEqual(0);
    await page.screenshot({ path: "qa-output/m3-delete-360.png", fullPage: true });
  });
});
