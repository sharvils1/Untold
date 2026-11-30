import { render, screen } from "@testing-library/react";
import { readFileSync, readdirSync, statSync } from "node:fs";
import { join, resolve } from "node:path";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { cardFixture } from "@/components/studio/fixtures";
import type { AiStatus, AvatarList } from "@/lib/api/types";

// TEST-AUTHORED data. The API client is mocked: nothing here reaches a provider.

const state = vi.hoisted(() => ({
  status: null as unknown,
  avatars: null as unknown,
  card: null as unknown,
  image: null as unknown,
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: vi.fn(), push: vi.fn(), refresh: vi.fn() }),
  redirect: vi.fn(),
  notFound: () => {
    throw new Error("NEXT_NOT_FOUND");
  },
}));
vi.mock("@/lib/api/client", () => {
  class ApiError extends Error {
    constructor(
      readonly code: string,
      message: string,
      readonly status: number,
    ) {
      super(message);
    }
  }
  return {
    ApiError,
    api: {
      getAiStatus: async () => {
        if (state.status instanceof Error) throw state.status;
        return state.status;
      },
      listAvatars: async () => state.avatars,
      getCard: async () => state.card,
      getCardProvenance: async () => ({ claims: [] }),
      getCardRevisions: async () => [],
      getCardRevision: async () => state.card,
      getIdentity: async () => ({ revision: 3 }),
      getCards: async () => ({
        identity_revision: 3,
        eligible_count: 4,
        minimum: 2,
        limit: 24,
        cards: [],
      }),
      getAvatarImage: async () => {
        if (state.image instanceof Error) throw state.image;
        return state.image;
      },
    },
  };
});
vi.mock("./actions", () => ({
  generateAction: vi.fn(),
  editAction: vi.fn(),
  regenerateAction: vi.fn(),
  deleteAction: vi.fn(),
}));
vi.mock("./ai-actions", () => ({
  previewProposalsAction: vi.fn(),
  createProposalsAction: vi.fn(),
  acceptProposalAction: vi.fn(),
  rejectProposalAction: vi.fn(),
  previewAvatarAction: vi.fn(),
  startAvatarAction: vi.fn(),
  pollAvatarAction: vi.fn(),
  selectAvatarAction: vi.fn(),
  deleteAvatarAction: vi.fn(),
}));

import { ApiError } from "@/lib/api/client";
import CardPage from "./[cardId]/page";
import AvatarsPage from "./avatars/page";
import { GET as imageRoute } from "./avatars/[avatarId]/image/route";
import StudioPage from "./page";

const feature = (available: boolean) => ({
  available,
  reason: available ? null : "not_configured",
  quota: {
    minute: { limit: 3, used: 0, left: 3 },
    hour: { limit: 5, used: 0, left: 5 },
    day: { limit: 20, used: 0, left: 20 },
  },
});
const status = (text: boolean, image: boolean): AiStatus => ({
  text: feature(text),
  image: feature(image),
  max_avatars: 12,
  photo_consent_version: "photo-consent-1",
});
const emptyList: AvatarList = { avatars: [], selected_id: null, max_avatars: 12, quota: {} };

beforeEach(() => {
  state.status = status(true, true);
  state.avatars = emptyList;
  state.card = cardFixture();
  state.image = null;
});

const cardPage = async () =>
  CardPage({
    params: Promise.resolve({ cardId: cardFixture().id }),
    searchParams: Promise.resolve({}),
  });

describe("card page with AI wording", () => {
  it("offers to ask the mirror when AI wording is available, next to the deterministic card", async () => {
    render(await cardPage());
    expect(screen.getByRole("heading", { name: "Ask the mirror for wording" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Show what will be sent" })).toBeInTheDocument();
    expect(screen.getByRole("img", { name: /^Folklore & Maps/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Save my changes" })).toBeInTheDocument();
  });

  it("shows the existing card and an honest note when AI wording is not set up", async () => {
    state.status = status(false, false);
    render(await cardPage());
    expect(screen.getByText(/AI wording is not set up on this server/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Show what will be sent" })).toBeNull();
    expect(screen.getByRole("img", { name: /^Folklore & Maps/ })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Regenerate this card" })).toBeInTheDocument();
  });

  it("still shows the card when the AI status cannot be read at all", async () => {
    state.status = new ApiError("api_unreachable", "x", 0);
    render(await cardPage());
    expect(screen.getByText(/AI wording is not set up on this server/)).toBeInTheDocument();
    expect(screen.getByRole("img", { name: /^Folklore & Maps/ })).toBeInTheDocument();
  });

  it("labels model-written text and shows where the wording came from", async () => {
    const card = cardFixture({
      origin: "ai_proposed",
      provenance: {
        proposal_id: "p",
        provider: "openai",
        model: "text-m",
        request_id: null,
        instruction_version: "card-copy-1",
        payload_hash: "a".repeat(64),
      },
    });
    card.content.title_source = "ai";
    card.content.description_source = "ai";
    state.card = card;
    render(await cardPage());
    expect(screen.getAllByText("Written by the mirror").length).toBeGreaterThanOrEqual(2);
    expect(screen.getByText("Proposed by openai (text-m)")).toBeInTheDocument();
  });
});

describe("studio gallery", () => {
  it("links to the avatars page", async () => {
    render(await StudioPage());
    expect(screen.getByRole("link", { name: "Avatars" })).toHaveAttribute(
      "href",
      "/app/studio/avatars",
    );
  });
});

describe("avatars page", () => {
  it("shows the creator when generation is available", async () => {
    render(await AvatarsPage());
    expect(screen.getByRole("heading", { level: 1, name: "Your avatar" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Show what will be sent" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Back to your cards" })).toHaveAttribute(
      "href",
      "/app/studio",
    );
  });

  it("explains that generation is off and hides the creator", async () => {
    state.status = status(true, false);
    render(await AvatarsPage());
    expect(screen.getByText(/Avatar generation is not set up/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Show what will be sent" })).toBeNull();
  });

  it("treats an unreadable status as unavailable but still lists avatars", async () => {
    state.status = new ApiError("api_unreachable", "x", 0);
    render(await AvatarsPage());
    expect(screen.getByText(/Avatar generation is not set up/)).toBeInTheDocument();
    expect(screen.getByText("No avatars yet.")).toBeInTheDocument();
  });
});

describe("avatar image route", () => {
  const call = (id: string) =>
    imageRoute(new Request("http://x"), { params: Promise.resolve({ avatarId: id }) });
  const UUID = "11111111-1111-4111-8111-111111111111";

  it("streams the picture privately, never cached", async () => {
    state.image = { data: new Uint8Array([1, 2, 3]).buffer, mime: "image/png" };
    const r = await call(UUID);
    expect(r.status).toBe(200);
    expect(r.headers.get("cache-control")).toBe("private, no-store");
    expect(r.headers.get("x-content-type-options")).toBe("nosniff");
    expect(r.headers.get("content-type")).toBe("image/png");
  });

  it("refuses anything that is not an id without calling the API", async () => {
    expect((await call("../../etc/passwd")).status).toBe(404);
    expect((await call("not-a-uuid")).status).toBe(404);
  });

  it("passes on not-found and unauthorised, and hides other failures", async () => {
    state.image = new ApiError("not_found", "x", 404);
    expect((await call(UUID)).status).toBe(404);
    state.image = new ApiError("unauthenticated", "x", 401);
    expect((await call(UUID)).status).toBe(401);
    state.image = new ApiError("storage_failed", "secret detail", 502);
    const r = await call(UUID);
    expect(r.status).toBe(502);
    expect(await r.text()).not.toContain("secret");
  });
});

describe("the browser bundle", () => {
  it("never mentions the provider key or endpoint", () => {
    const root = resolve(__dirname, "../../..");
    const hits: string[] = [];
    const walk = (dir: string) => {
      for (const name of readdirSync(dir)) {
        const path = join(dir, name);
        if (statSync(path).isDirectory()) {
          if (name !== "node_modules" && name !== ".next") walk(path);
        } else if (/\.(ts|tsx)$/.test(name) && !/\.test\./.test(name)) {
          const text = readFileSync(path, "utf8");
          if (/OPENAI_API_KEY|api\.openai\.com|NEXT_PUBLIC_OPENAI|sk-[A-Za-z0-9]{20}/.test(text)) {
            hits.push(path);
          }
        }
      }
    };
    walk(root);
    expect(hits).toEqual([]);
  });
});
