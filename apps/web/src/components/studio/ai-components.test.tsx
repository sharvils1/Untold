import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { AiResult } from "@/app/app/studio/ai-actions";
import type {
  AiCreateResult,
  AiPreview,
  AiProposal,
  Avatar,
  AvatarList,
  AvatarPreview,
} from "@/lib/api/types";
import { AskTheMirror, type AskTheMirrorActions } from "./AskTheMirror";
import { AvatarStudio, type AvatarActions } from "./AvatarStudio";
import { cardFixture } from "./fixtures";

const nav = vi.hoisted(() => ({ replace: vi.fn(), push: vi.fn(), refresh: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => nav }));

// Everything below is TEST-AUTHORED data and fake actions. Nothing here is a real AI response.

const ok = <T,>(data: T): AiResult<T> => ({ ok: true, data });
const bad = (code: string, message = "server words"): AiResult<never> => ({
  ok: false,
  code,
  message,
});

const previewData = (): AiPreview => ({
  identity_revision: 3,
  instructions: "Use only words that appear in the claims.",
  payload: {
    instruction_version: "card-copy-1",
    claims: [
      {
        alias: "c1",
        label: "Folklore",
        value: "Likes reading folk tales.",
        kind: "observed",
        confidence: "0.800",
      },
      {
        alias: "c2",
        label: "Maps",
        value: "Collects old maps.",
        kind: "inferred",
        confidence: "0.400",
      },
    ],
  },
  payload_hash: "a".repeat(64),
  provider: "openai",
  model: "text-m",
  available: true,
  quota: { hour: { limit: 20, used: 1, left: 19 } },
});

const proposal = (over: Partial<AiProposal> = {}): AiProposal => {
  const content = cardFixture().content;
  return {
    id: "p-1",
    status: "proposed",
    identity_revision: 3,
    provider: "openai",
    model: "text-m",
    instruction_version: "card-copy-1",
    content: {
      ...content,
      title: "Folklore and maps",
      title_source: "ai",
      description: "Likes reading folk tales. Inferred: Collects old maps.",
      description_source: "ai",
      art: { ...content.art, source: "ai" },
    },
    content_hash: "c".repeat(64),
    baseline: content,
    existing_card: null,
    card_id: null,
    created_at: "2026-01-01T00:00:00Z",
    decided_at: null,
    ...over,
  };
};

const created = (over: Partial<AiCreateResult> = {}): AiCreateResult => ({
  proposals: [proposal()],
  rejected: [],
  quota: {},
  ...over,
});

function actions(over: Partial<AskTheMirrorActions> = {}): AskTheMirrorActions {
  return {
    preview: vi.fn(async () => ok(previewData())),
    create: vi.fn(async () => ok(created())),
    accept: vi.fn(async () => ok({ card: cardFixture(), created: false })),
    reject: vi.fn(async () => ok({ status: "rejected" as const })),
    ...over,
  };
}

function ask(a: AskTheMirrorActions, available = true) {
  return render(<AskTheMirror card={cardFixture()} available={available} actions={a} />);
}

beforeEach(() => {
  vi.clearAllMocks();
});

describe("AskTheMirror", () => {
  it("says honestly that AI wording is off and offers no control for it", () => {
    ask(actions(), false);
    expect(screen.getByText(/AI wording is not set up on this server/)).toBeInTheDocument();
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.queryByRole("checkbox")).toBeNull();
  });

  it("sends nothing until the user has seen the exact payload and chosen to send it", async () => {
    const a = actions();
    ask(a);
    expect(screen.getAllByRole("checkbox")).toHaveLength(2);
    await userEvent.click(screen.getByRole("button", { name: "Show what will be sent" }));
    expect(a.preview).toHaveBeenCalledWith([
      "11111111-1111-4111-8111-111111111111",
      "33333333-3333-4333-8333-333333333333",
    ]);
    const group = screen.getByRole("group", { name: "This is exactly what will be sent" });
    expect(within(group).getByText("Folklore")).toBeInTheDocument();
    expect(within(group).getByText("Collects old maps.")).toBeInTheDocument();
    expect(within(group).getByText(/inferred, confidence 0.400/)).toBeInTheDocument();
    expect(screen.getByText(/openai, text-m/)).toBeInTheDocument();
    expect(a.create).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "Send to openai" }));
    expect(a.create).toHaveBeenCalledWith(expect.any(Array), 3, "a".repeat(64));
  });

  it("only sends the statements the user ticked", async () => {
    const a = actions();
    ask(a);
    await userEvent.click(screen.getByRole("checkbox", { name: "Maps" }));
    await userEvent.click(screen.getByRole("button", { name: "Show what will be sent" }));
    expect(a.preview).toHaveBeenCalledWith(["11111111-1111-4111-8111-111111111111"]);
  });

  it("will not preview with nothing ticked", async () => {
    const a = actions();
    ask(a);
    for (const box of screen.getAllByRole("checkbox")) await userEvent.click(box);
    await userEvent.click(screen.getByRole("button", { name: "Show what will be sent" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Tick at least one statement.");
    expect(a.preview).not.toHaveBeenCalled();
  });

  it("shows progress while waiting and the proposals after, beside the standard wording", async () => {
    let release: (r: AiResult<AiCreateResult>) => void = () => {};
    const a = actions({
      create: vi.fn(() => new Promise<AiResult<AiCreateResult>>((res) => (release = res))),
    });
    ask(a);
    await userEvent.click(screen.getByRole("button", { name: "Show what will be sent" }));
    await userEvent.click(screen.getByRole("button", { name: "Send to openai" }));
    expect(screen.getByRole("status")).toHaveTextContent("Asking the mirror");
    expect(screen.queryByRole("button", { name: "Send to openai" })).toBeNull();
    await act(async () => release(ok(created())));
    expect(screen.getByText("Proposed by openai (text-m)")).toBeInTheDocument();
    expect(screen.getByText("Written by the mirror")).toBeInTheDocument();
    expect(screen.getByText(/Standard wording: Folklore & Maps/)).toBeInTheDocument();
    expect(screen.getByText(/Lines marked Inferred/)).toBeInTheDocument();
    expect(screen.getByRole("textbox", { name: "Title" })).toHaveValue("Folklore and maps");
  });

  it("keeps a proposal only on accept, sending just what the user changed", async () => {
    const a = actions();
    ask(a);
    await userEvent.click(screen.getByRole("button", { name: "Show what will be sent" }));
    await userEvent.click(screen.getByRole("button", { name: "Send to openai" }));
    await userEvent.click(await screen.findByRole("button", { name: "Keep this wording" }));
    expect(a.accept).toHaveBeenCalledWith("p-1", {});
    expect(await screen.findByText("Kept as a new card.")).toBeInTheDocument();
    expect(nav.refresh).toHaveBeenCalled();
  });

  it("sends an edited title and the version of the card it will become a revision of", async () => {
    const a = actions({
      create: vi.fn(async () =>
        ok(
          created({
            proposals: [proposal({ existing_card: { id: cardFixture().id, version: 4 } })],
          }),
        ),
      ),
      accept: vi.fn(async () => ok({ card: cardFixture(), created: false })),
    });
    ask(a);
    await userEvent.click(screen.getByRole("button", { name: "Show what will be sent" }));
    await userEvent.click(screen.getByRole("button", { name: "Send to openai" }));
    const title = await screen.findByRole("textbox", { name: "Title" });
    await userEvent.clear(title);
    await userEvent.type(title, "My words");
    await userEvent.click(screen.getByRole("button", { name: "Keep this wording" }));
    expect(a.accept).toHaveBeenCalledWith("p-1", { title: "My words", expected_version: 4 });
    expect(await screen.findByText("Kept as a new revision of this card.")).toBeInTheDocument();
  });

  it("can discard a proposal", async () => {
    const a = actions();
    ask(a);
    await userEvent.click(screen.getByRole("button", { name: "Show what will be sent" }));
    await userEvent.click(screen.getByRole("button", { name: "Send to openai" }));
    await userEvent.click(await screen.findByRole("button", { name: "Discard" }));
    expect(a.reject).toHaveBeenCalledWith("p-1");
    expect((await screen.findAllByText("Discarded.")).length).toBeGreaterThan(0);
    expect(screen.queryByRole("button", { name: "Keep this wording" })).toBeNull();
  });

  it("tells the truth when nothing could be verified", async () => {
    const a = actions({
      create: vi.fn(async () =>
        ok(created({ proposals: [], rejected: ["unsupported_claim", "invalid_shape"] })),
      ),
    });
    ask(a);
    await userEvent.click(screen.getByRole("button", { name: "Show what will be sent" }));
    await userEvent.click(screen.getByRole("button", { name: "Send to openai" }));
    expect(await screen.findByText(/none of it was kept/)).toBeInTheDocument();
    expect(screen.getByText(/2 suggestions were discarded/)).toBeInTheDocument();
  });

  it.each([
    ["rate_limited", /asked a lot/],
    ["provider_unavailable", /could not be reached/],
    ["provider_timeout", /took too long/],
    ["moderation_blocked", /declined/],
    ["payload_changed", /Look at it again/],
  ])("shows a clear error for %s and lets the user try again", async (code, text) => {
    const create = vi.fn().mockResolvedValueOnce(bad(code)).mockResolvedValueOnce(ok(created()));
    ask(actions({ create }));
    await userEvent.click(screen.getByRole("button", { name: "Show what will be sent" }));
    await userEvent.click(screen.getByRole("button", { name: "Send to openai" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(text);
    // back at the preview, so the user sees what would be sent again before retrying
    await userEvent.click(screen.getByRole("button", { name: "Send to openai" }));
    expect(await screen.findByText("Written by the mirror")).toBeInTheDocument();
    expect(create).toHaveBeenCalledTimes(2);
  });

  it("asks the page to reload when the identity moved", async () => {
    ask(actions({ create: vi.fn(async () => bad("stale_identity")) }));
    await userEvent.click(screen.getByRole("button", { name: "Show what will be sent" }));
    await userEvent.click(screen.getByRole("button", { name: "Send to openai" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/identity changed/);
    expect(nav.refresh).toHaveBeenCalled();
  });

  it("goes to sign-in when the session ended", async () => {
    ask(
      actions({
        preview: vi.fn(
          async () =>
            ({ ok: false, code: "unauthenticated", message: "x", unauthenticated: true }) as const,
        ),
      }),
    );
    await userEvent.click(screen.getByRole("button", { name: "Show what will be sent" }));
    expect(nav.replace).toHaveBeenCalledWith(expect.stringContaining("/sign-in"));
  });

  it("survives a thrown action", async () => {
    ask(
      actions({
        create: vi.fn(async () => {
          throw new Error("network");
        }),
      }),
    );
    await userEvent.click(screen.getByRole("button", { name: "Show what will be sent" }));
    await userEvent.click(screen.getByRole("button", { name: "Send to openai" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Something went wrong");
  });

  it("can go back from the preview without sending", async () => {
    const a = actions();
    ask(a);
    await userEvent.click(screen.getByRole("button", { name: "Show what will be sent" }));
    await userEvent.click(screen.getByRole("button", { name: "Go back" }));
    expect(a.create).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Show what will be sent" })).toBeInTheDocument();
  });
});

// ---- avatars --------------------------------------------------------------------------------

const avatar = (over: Partial<Avatar> = {}): Avatar => ({
  id: "a-1",
  status: "succeeded",
  spec: { mode: "archetype", archetype: "keeper", palette: "ink", motif: "lantern", mood: "calm" },
  used_photo: false,
  model: "img-m",
  size: "1024x1024",
  quality: "low",
  selected: false,
  has_image: true,
  mime: "image/png",
  bytes: 1000,
  usage: {},
  attempts: 1,
  error_code: null,
  error_message: null,
  can_regenerate: true,
  created_at: new Date().toISOString(),
  finished_at: new Date().toISOString(),
  ...over,
});

const list = (avatars: Avatar[] = [], max = 12): AvatarList => ({
  avatars,
  selected_id: null,
  max_avatars: max,
  quota: {},
});

const avatarPreview = (over: Partial<AvatarPreview> = {}): AvatarPreview => ({
  prompt: "A stylised avatar of a keeper. Avoid: distorted eyes. No text.",
  spec: {
    mode: "archetype",
    archetype: "seer",
    palette: "ink",
    motif: "lantern",
    mood: "calm",
    gender_presentation: "no_preference",
    apparent_age: "no_preference",
  },
  prompt_hash: "b".repeat(64),
  sends_photo: false,
  consent: null,
  provider: "openai",
  model: "img-m",
  size: "1024x1024",
  quality: "low",
  available: true,
  quota: { hour: { limit: 5, used: 0, left: 5 }, day: { limit: 20, used: 0, left: 20 } },
  kept: 0,
  max_avatars: 12,
  ...over,
});

function avatarActions(over: Partial<AvatarActions> = {}): AvatarActions {
  return {
    preview: vi.fn(async () => ok(avatarPreview())),
    start: vi.fn(async () => ok(avatar({ status: "pending", has_image: false, mime: null }))),
    poll: vi.fn(async () => ok(avatar())),
    select: vi.fn(async (id: string) => ok(avatar({ id, selected: true }))),
    remove: vi.fn(async () => ok({ deleted: true })),
    ...over,
  };
}

function studio(a: AvatarActions, initial = list(), available = true) {
  return render(<AvatarStudio initial={initial} available={available} actions={a} pollMs={5} />);
}

describe("AvatarStudio", () => {
  it("shows the gallery but no creation control when generation is unavailable", () => {
    studio(avatarActions(), list([avatar()]), false);
    expect(screen.getByText(/Avatar generation is not set up/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Show what will be sent" })).toBeNull();
    expect(screen.getByRole("img", { name: /Avatar: keeper, calm/ })).toHaveAttribute(
      "src",
      "/app/studio/avatars/a-1/image",
    );
  });

  it("has an honest empty state", () => {
    studio(avatarActions());
    expect(screen.getByText("No avatars yet.")).toBeInTheDocument();
  });

  it("previews the user's choices, keeps the exact prompt folded away, and starts only on the second click", async () => {
    const a = avatarActions();
    studio(a);
    await userEvent.selectOptions(screen.getByLabelText("Archetype"), "seer");
    await userEvent.click(screen.getByRole("button", { name: "Show what will be sent" }));
    expect(a.preview).toHaveBeenCalledWith({
      mode: "archetype",
      archetype: "seer",
      palette: "ink",
      motif: "lantern",
      mood: "calm",
      gender_presentation: "no_preference",
      apparent_age: "no_preference",
    });
    expect(
      screen.getByText("A character from an archetype, seer, ink, lantern, calm"),
    ).toBeInTheDocument();
    const exact = screen.getByText("A stylised avatar of a keeper. Avoid: distorted eyes. No text.");
    expect(exact).not.toBeVisible();
    expect(exact.closest("details")).not.toHaveAttribute("open");
    await userEvent.click(screen.getByText("See the exact words sent"));
    expect(exact).toBeVisible();
    expect(screen.getByText(/Nothing from your identity is used/)).toBeInTheDocument();
    expect(screen.getByText(/Left: 5 this hour, 20 today/)).toBeInTheDocument();
    expect(a.start).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "Make my avatar" }));
    const form = (a.start as ReturnType<typeof vi.fn>).mock.calls[0]![0] as FormData;
    expect(form.get("prompt_hash")).toBe("b".repeat(64));
    expect(form.get("archetype")).toBe("seer");
    expect(form.get("photo_file")).toBeNull();
    expect(form.get("photo_consent")).toBeNull();
  });

  it("shows progress while the picture is made, then the picture", async () => {
    let polls = 0;
    const a = avatarActions({
      poll: vi.fn(async () =>
        ++polls < 3 ? ok(avatar({ status: "pending", has_image: false })) : ok(avatar()),
      ),
    });
    studio(a);
    await userEvent.click(screen.getByRole("button", { name: "Show what will be sent" }));
    await userEvent.click(screen.getByRole("button", { name: "Make my avatar" }));
    expect((await screen.findAllByText(/The mirror is painting/)).length).toBeGreaterThan(0);
    expect(screen.queryByRole("button", { name: "Show what will be sent" })).toBeNull();
    expect(await screen.findByRole("img", { name: /Avatar: keeper/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Show what will be sent" })).toBeInTheDocument();
  });

  it("shows the real reason a generation failed and lets the user retry with the same choices", async () => {
    const failed = avatar({
      status: "failed",
      has_image: false,
      error_code: "moderation_blocked",
      error_message: "The AI provider declined this request. Change the choices and retry.",
    });
    const a = avatarActions({ poll: vi.fn(async () => ok(failed)) });
    studio(a);
    await userEvent.click(screen.getByRole("button", { name: "Show what will be sent" }));
    await userEvent.click(screen.getByRole("button", { name: "Make my avatar" }));
    expect((await screen.findAllByText(/declined this request/)).length).toBeGreaterThan(0);
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(screen.getByLabelText("Archetype")).toHaveValue("keeper");
    expect(screen.getByRole("button", { name: "Show what will be sent" })).toBeInTheDocument();
  });

  it.each([
    ["rate_limited", /asked a lot/],
    ["capacity_reached", /all the pictures it can/],
    ["avatar_limit", /as many avatars/],
    ["generation_in_progress", /already being made/],
    ["payload_changed", /Look at it again/],
  ])("shows %s and returns to the preview", async (code, text) => {
    const a = avatarActions({ start: vi.fn(async () => bad(code)) });
    studio(a);
    await userEvent.click(screen.getByRole("button", { name: "Show what will be sent" }));
    await userEvent.click(screen.getByRole("button", { name: "Make my avatar" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(text);
    expect(screen.getByRole("button", { name: "Make my avatar" })).toBeInTheDocument();
  });

  it("needs a photo and explicit consent before a photo is sent", async () => {
    const a = avatarActions({
      preview: vi.fn(async () =>
        ok(
          avatarPreview({
            sends_photo: true,
            consent: {
              version: "photo-consent-1",
              text: "I agree that this photo is sent to OpenAI once.",
            },
          }),
        ),
      ),
    });
    studio(a);
    await userEvent.click(screen.getByRole("radio", { name: "My photo, redrawn" }));
    await userEvent.click(screen.getByRole("button", { name: "Show what will be sent" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Choose a photo first.");
    expect(a.preview).not.toHaveBeenCalled();

    const file = new File([new Uint8Array([1, 2, 3])], "me.jpg", { type: "image/jpeg" });
    await userEvent.upload(screen.getByLabelText("Your photo"), file);
    await userEvent.click(screen.getByRole("button", { name: "Show what will be sent" }));
    expect(screen.getByText(/Your photo \(me.jpg\) is sent with it/)).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Make my avatar" }));
    expect(screen.getByRole("alert")).toHaveTextContent("Photo stylising needs your agreement.");
    expect(a.start).not.toHaveBeenCalled();

    await userEvent.click(screen.getByRole("checkbox"));
    await userEvent.click(screen.getByRole("button", { name: "Make my avatar" }));
    const form = (a.start as ReturnType<typeof vi.fn>).mock.calls[0]![0] as FormData;
    expect(form.get("photo_consent")).toBe("true");
    expect(form.get("consent_version")).toBe("photo-consent-1");
    expect((form.get("photo_file") as File).name).toBe("me.jpg");
  });

  it("selects one avatar and shows which is selected", async () => {
    const a = avatarActions();
    studio(a, list([avatar({ id: "a-1" }), avatar({ id: "a-2", selected: true })]));
    expect(screen.getAllByText(/Selected/)).toHaveLength(1);
    await userEvent.click(screen.getByRole("button", { name: "Use this one" }));
    expect(a.select).toHaveBeenCalledWith("a-1");
    await waitFor(() => expect(screen.getAllByText(/Selected/)).toHaveLength(1));
    expect(screen.getAllByRole("button", { name: "Use this one" })).toHaveLength(1);
  });

  it("regenerates by returning to the preview with the same choices", async () => {
    const a = avatarActions();
    studio(
      a,
      list([
        avatar({
          spec: {
            mode: "abstract",
            archetype: "sage",
            palette: "rust",
            motif: "moon",
            mood: "solemn",
          },
        }),
      ]),
    );
    await userEvent.click(screen.getByRole("button", { name: "Make another like it" }));
    expect(screen.getByLabelText("Archetype")).toHaveValue("sage");
    expect(screen.getByLabelText("Palette")).toHaveValue("rust");
    expect(a.start).not.toHaveBeenCalled();
  });

  it("offers no regenerate for a photo avatar and says why", () => {
    studio(
      avatarActions(),
      list([
        avatar({
          used_photo: true,
          can_regenerate: false,
          spec: {
            mode: "photo",
            archetype: "keeper",
            palette: "ink",
            motif: "lantern",
            mood: "calm",
          },
        }),
      ]),
    );
    expect(screen.getByText(/Photos are not kept/)).toBeInTheDocument();
  });

  it("asks before deleting and removes the avatar", async () => {
    const a = avatarActions();
    studio(a, list([avatar()]));
    await userEvent.click(screen.getByRole("button", { name: "Delete" }));
    expect(a.remove).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "Keep it" }));
    await userEvent.click(screen.getByRole("button", { name: "Delete" }));
    await userEvent.click(screen.getByRole("button", { name: "Yes, delete this avatar" }));
    expect(a.remove).toHaveBeenCalledWith("a-1");
    await waitFor(() => expect(screen.getByText("No avatars yet.")).toBeInTheDocument());
  });

  it("keeps the avatar and says so when deleting fails", async () => {
    const a = avatarActions({ remove: vi.fn(async () => bad("storage_failed")) });
    studio(a, list([avatar()]));
    await userEvent.click(screen.getByRole("button", { name: "Delete" }));
    await userEvent.click(screen.getByRole("button", { name: "Yes, delete this avatar" }));
    expect(await screen.findByRole("alert")).toHaveTextContent(/could not be stored or deleted/);
    expect(screen.getByRole("img", { name: /Avatar: keeper/ })).toBeInTheDocument();
  });

  it("does not offer to make a picture when the avatar limit is reached", () => {
    studio(avatarActions(), list([avatar({ id: "a" }), avatar({ id: "b" })], 2));
    expect(screen.getByText(/as many avatars as the studio can hold/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Show what will be sent" })).toBeNull();
  });

  it("labels each avatar private and gives every control an accessible name", () => {
    studio(avatarActions(), list([avatar()]));
    expect(screen.getAllByText("Private. Only you can see this.").length).toBe(1);
    for (const b of screen.getAllByRole("button")) expect(b).toHaveAccessibleName();
    fireEvent.keyDown(document.body, { key: "Tab" });
  });
});
