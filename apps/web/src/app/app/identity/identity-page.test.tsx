import { render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type {
  IdentityAttribute,
  IdentityAttributeDetail,
  IdentityView,
  Snapshot,
} from "@/lib/api/types";

const state = vi.hoisted(() => ({
  view: null as unknown,
  detail: null as unknown,
  snapshot: null as unknown,
}));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: vi.fn(), push: vi.fn(), refresh: vi.fn() }),
  redirect: vi.fn(),
  notFound: vi.fn(),
}));
vi.mock("@/lib/api/client", () => ({
  ApiError: class extends Error {},
  api: {
    getIdentity: async () => state.view,
    getIdentityAttribute: async () => state.detail,
    getSnapshot: async () => state.snapshot,
    getSnapshots: async () => [],
    getRevisions: async () => [],
    getProviders: async () => [{ id: "claude", label: "Claude", summary: "" }],
  },
}));
vi.mock("./actions", () => ({
  authorAction: vi.fn(),
  updateAction: vi.fn(),
  removeAction: vi.fn(),
  restoreAction: vi.fn(),
  saveSnapshotAction: vi.fn(),
  promoteAction: vi.fn(),
}));

import AttributePage from "./[attributeId]/page";
import IdentityPage from "./page";
import SnapshotPage from "./versions/[snapshotId]/page";
import VersionsPage from "./versions/page";

const ID = "11111111-1111-4111-8111-111111111111";
const attr = (over: Partial<IdentityAttribute> = {}): IdentityAttribute => ({
  id: ID,
  key: "interest/folklore",
  origin: "promoted",
  category: "interest",
  label: "Folklore",
  value: "Likes folk tales.",
  original_label: "Folklore",
  original_value: "Likes folk tales.",
  basis: "explicit",
  confidence: 0.8,
  status: "confirmed",
  visibility: "private",
  version: 1,
  promoted_decision_id: 3,
  support: "supported",
  source_count: 1,
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
  removed_at: null,
  ...over,
});
const view = (over: Partial<IdentityView> = {}): IdentityView => ({
  revision: 2,
  attributes: [],
  removed: [],
  latest_snapshot: null,
  ...over,
});

beforeEach(() => {
  document.body.innerHTML = "";
});

describe("identity page", () => {
  it("is honest when nothing has been kept, and still lets you write your own", async () => {
    state.view = view();
    render(await IdentityPage());
    expect(screen.getByText("Nothing kept yet")).toBeInTheDocument();
    expect(screen.getByRole("form", { name: "Write your own" })).toBeInTheDocument();
    expect(
      screen.getByText(/Nothing arrives on its own, everything starts private/),
    ).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "From your assistants" })).toBeNull();
  });

  it("keeps assistant-derived and self-written statements apart", async () => {
    state.view = view({
      attributes: [
        attr(),
        attr({
          id: "22222222-2222-4222-8222-222222222222",
          label: "Night walks",
          origin: "authored",
          basis: "user_stated",
          confidence: null,
          support: "authored",
        }),
      ],
    });
    render(await IdentityPage());
    const promoted = screen.getByRole("region", { name: "From your assistants" });
    const authored = screen.getByRole("region", { name: "Written by you" });
    expect(
      within(promoted).getByRole("heading", { name: "Folklore", level: 3 }),
    ).toBeInTheDocument();
    expect(
      within(authored).getByRole("heading", { name: "Night walks", level: 3 }),
    ).toBeInTheDocument();
    expect(within(promoted).queryByText("Night walks")).toBeNull();
  });

  it("lists removed statements separately so they can be restored", async () => {
    state.view = view({ removed: [attr({ status: "removed", label: "Gone" })] });
    render(await IdentityPage());
    expect(screen.getByRole("heading", { name: "Removed" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Gone" })).toHaveAttribute(
      "href",
      `/app/identity/${ID}`,
    );
  });
});

describe("attribute page", () => {
  const detail = (over: Partial<IdentityAttributeDetail> = {}): IdentityAttributeDetail => ({
    attribute: attr(),
    sources: [
      {
        role: "chosen",
        state: "available",
        provider: "claude",
        extraction_id: "e1",
        label: "Folklore",
        value: "Likes folk tales.",
        basis: "explicit",
        confidence: 0.8,
        evidence: [{ provider: "claude", kind: "quote", text: "You told me about folk tales." }],
      },
    ],
    history: [
      {
        revision: 1,
        action: "promote",
        before: null,
        after: { label: "Folklore", value: "Likes folk tales." },
        created_at: "2026-01-01T10:00:00Z",
      },
    ],
    ...over,
  });
  const params = { params: Promise.resolve({ attributeId: ID }) };

  it("shows evidence per source, the basis and the history", async () => {
    state.detail = detail();
    render(await AttributePage(params));
    expect(screen.getByText("You told me about folk tales.")).toBeInTheDocument();
    expect(screen.getByText(/Claude/)).toBeInTheDocument();
    expect(screen.getByText("Stated")).toBeInTheDocument();
    expect(screen.getByText("Added from a comparison")).toBeInTheDocument();
    expect(screen.getByText("Private")).toBeInTheDocument();
  });

  it("says plainly when a source was deleted and shows no evidence for it", async () => {
    state.detail = detail({
      attribute: attr({ support: "source_deleted" }),
      sources: [
        {
          role: "chosen",
          state: "deleted",
          provider: null,
          extraction_id: null,
          label: null,
          value: null,
          basis: null,
          confidence: null,
          evidence: [],
        },
      ],
    });
    render(await AttributePage(params));
    expect(screen.getByText("A source was deleted. Its evidence is gone.")).toBeInTheDocument();
    expect(screen.queryByText("You told me about folk tales.")).toBeNull();
    expect(screen.queryByRole("button", { name: "Make public…" })).toBeNull();
  });

  it("marks a rejected source and explains it", async () => {
    const d = detail({ attribute: attr({ support: "source_rejected" }) });
    d.sources[0]!.state = "rejected";
    state.detail = d;
    render(await AttributePage(params));
    expect(screen.getByText("You rejected this source")).toBeInTheDocument();
  });

  it("has no assistant story for something you wrote", async () => {
    state.detail = detail({
      attribute: attr({
        origin: "authored",
        basis: "user_stated",
        confidence: null,
        support: "authored",
      }),
      sources: [],
    });
    render(await AttributePage(params));
    expect(screen.getByText(/No assistant is behind this/)).toBeInTheDocument();
    expect(screen.getByText(/no assistant confidence/)).toBeInTheDocument();
  });

  it("shows what an edit changed", async () => {
    const d = detail({ attribute: attr({ status: "edited", version: 2, value: "New." }) });
    d.history.push({
      revision: 2,
      action: "edit",
      before: { label: "Folklore", value: "Likes folk tales." },
      after: { label: "Folklore", value: "New." },
      created_at: "2026-01-02T10:00:00Z",
    });
    state.detail = d;
    render(await AttributePage(params));
    expect(screen.getByText("Wording changed")).toBeInTheDocument();
    expect(screen.getByText(/Before: Folklore: Likes folk tales\./)).toBeInTheDocument();
    expect(screen.getByText("Edited by you")).toBeInTheDocument();
  });
});

describe("versions pages", () => {
  it("does not offer to save an empty identity", async () => {
    state.view = view({ revision: 0 });
    render(await VersionsPage());
    expect(screen.getByText(/nothing in your identity to save/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Save this version" })).toBeNull();
    expect(screen.getByText("No versions saved yet.")).toBeInTheDocument();
  });

  it("offers saving when there is something and shows a frozen version", async () => {
    state.view = view({ attributes: [attr()] });
    render(await VersionsPage());
    expect(screen.getByRole("button", { name: "Save this version" })).toBeInTheDocument();
    document.body.innerHTML = "";
    state.snapshot = {
      id: ID,
      version: 3,
      revision: 5,
      content_hash: "ab".repeat(32),
      attribute_count: 1,
      created_at: "2026-01-01T00:00:00Z",
      content: {
        format: 1,
        attributes: [
          {
            id: ID,
            key: "k",
            category: "interest",
            label: "Folklore",
            value: "Likes folk tales.",
            basis: "explicit",
            confidence: "0.800",
            visibility: "private",
            origin: "promoted",
            edited: false,
          },
        ],
      },
    } satisfies Snapshot;
    render(await SnapshotPage({ params: Promise.resolve({ snapshotId: ID }) }));
    expect(screen.getByRole("heading", { name: "Version 3", level: 1 })).toBeInTheDocument();
    expect(screen.getByText("Folklore")).toBeInTheDocument();
    expect(screen.getByText(/never changes/)).toBeInTheDocument();
    expect(screen.queryByText(/evidence/i)).toBeNull();
  });
});
