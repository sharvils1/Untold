import { render, screen, within } from "@testing-library/react";
import { renderToStaticMarkup } from "react-dom/server";
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { cardFixture } from "@/components/studio/fixtures";
import type {
  CardClaimProvenance,
  CardList,
  CardRecord,
  CardRevision,
  CardRevisionSummary,
} from "@/lib/api/types";

const state = vi.hoisted(() => ({
  list: null as unknown,
  card: null as unknown,
  provenance: [] as unknown,
  revisions: [] as unknown,
  revision: null as unknown,
  notFound: false,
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
      getCards: async () => state.list,
      getCard: async () => {
        if (state.notFound) throw new ApiError("not_found", "x", 404);
        return state.card;
      },
      getCardProvenance: async () => ({ claims: state.provenance }),
      getCardRevisions: async () => state.revisions,
      getCardRevision: async () => state.revision,
      getIdentity: async () => ({ revision: 5 }),
    },
  };
});
vi.mock("./actions", () => ({
  generateAction: vi.fn(),
  editAction: vi.fn(),
  regenerateAction: vi.fn(),
  deleteAction: vi.fn(),
}));

import CardPage from "./[cardId]/page";
import StudioPage from "./page";

const list = (over: Partial<CardList> = {}): CardList => ({
  identity_revision: 5,
  eligible_count: 4,
  minimum: 2,
  limit: 24,
  cards: [],
  ...over,
});

const other = (n: number, title: string): CardRecord => {
  const c = cardFixture({ id: `00000000-0000-4000-8000-00000000000${n}` });
  c.content.title = title;
  return c;
};

const FOLKLORE = "11111111-1111-4111-8111-111111111111";

const prov = (): CardClaimProvenance[] => [
  {
    attribute_id: FOLKLORE,
    state: "current",
    support: "supported",
    sources: [
      {
        role: "chosen",
        state: "available",
        provider: "claude",
        extraction_id: null,
        label: null,
        value: null,
        basis: null,
        confidence: null,
        evidence: [
          { provider: "claude", kind: "quote", text: "I keep coming back to folk tales." },
        ],
      },
    ],
  },
  {
    attribute_id: "33333333-3333-4333-8333-333333333333",
    state: "current",
    support: "authored",
    sources: [],
  },
];

const history = (): CardRevisionSummary[] => [
  {
    revision: 2,
    origin: "edited",
    identity_revision: 3,
    identity_hash: "a".repeat(64),
    snapshot_id: null,
    variant: 0,
    content_hash: "c".repeat(64),
    title: "Mine",
    created_at: "2026-01-02T10:00:00Z",
  },
  {
    revision: 1,
    origin: "generated",
    identity_revision: 3,
    identity_hash: "a".repeat(64),
    snapshot_id: null,
    variant: 0,
    content_hash: "b".repeat(64),
    title: "Folklore & Maps",
    created_at: "2026-01-01T10:00:00Z",
  },
];

beforeEach(() => {
  state.notFound = false;
  state.provenance = prov();
  state.revisions = history();
});

describe("studio gallery", () => {
  it("explains what is missing when the identity is too small, and links to the fix", async () => {
    state.list = list({ eligible_count: 1 });
    render(await StudioPage());
    expect(
      screen.getByRole("heading", { name: "The mirror needs more of you" }),
    ).toBeInTheDocument();
    expect(screen.getByText(/You have kept 1 so far/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Compare your assistants" })).toHaveAttribute(
      "href",
      "/app/reconcile",
    );
    expect(screen.getByRole("link", { name: "Write your own" })).toHaveAttribute(
      "href",
      "/app/identity",
    );
    expect(screen.queryByRole("button", { name: /conjure/i })).toBeNull();
    expect(screen.queryByRole("img")).toBeNull();
  });

  it("offers to make cards when the identity is ready and no card exists", async () => {
    state.list = list();
    render(await StudioPage());
    expect(screen.getByRole("heading", { name: "No cards yet" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Conjure cards" })).toBeInTheDocument();
  });

  it("shows a stage card and a gallery, each one link with a name", async () => {
    state.list = list({ cards: [other(1, "First"), other(2, "Second"), other(3, "Third")] });
    render(await StudioPage());
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Your reflections");
    const links = screen.getAllByRole("link", { name: /^Open the card/ });
    expect(links.map((l) => l.getAttribute("aria-label"))).toEqual([
      "Open the card First",
      "Open the card Second",
      "Open the card Third",
    ]);
    expect(screen.getByRole("button", { name: "Conjure more cards" })).toBeInTheDocument();
    expect(screen.getAllByText("Private").length).toBeGreaterThanOrEqual(3);
  });

  it("flags out-of-date cards with words", async () => {
    state.list = list({ cards: [other(1, "A"), { ...other(2, "B"), freshness: "outdated" }] });
    render(await StudioPage());
    expect(screen.getAllByText("Out of date")).toHaveLength(1);
  });

  it("stops offering more cards at the limit and says why", async () => {
    state.list = list({ limit: 2, cards: [other(1, "A"), other(2, "B")] });
    render(await StudioPage());
    expect(screen.queryByRole("button", { name: "Conjure more cards" })).toBeNull();
    expect(screen.getByText(/as many cards as the studio can hold/)).toBeInTheDocument();
  });

  it("has no control for anything not built", async () => {
    state.list = list({ cards: [other(1, "A")] });
    render(await StudioPage());
    expect(screen.queryByRole("button", { name: /share|publish|follow|public/i })).toBeNull();
    expect(screen.queryByRole("link", { name: /share|publish|follow|public/i })).toBeNull();
  });

  it("moves with motion-safe classes only", async () => {
    state.list = list({ cards: [other(1, "A"), other(2, "B")] });
    const { container } = render(await StudioPage());
    const classes = Array.from(container.querySelectorAll("[class]")).map(
      (e) => e.getAttribute("class") ?? "",
    );
    for (const c of classes.join(" ").split(/\s+/)) {
      if (/translate|transition-transform|animate/.test(c))
        expect(c, c).toMatch(/^(motion-safe:|group-)/);
    }
    const effects = readFileSync(
      resolve(process.cwd(), "../../packages/ui/src/styles/effects.css"),
      "utf8",
    );
    expect(effects).toMatch(
      /prefers-reduced-motion: reduce[\s\S]*\.untold-fog[\s\S]*animation: none/,
    );
    expect(effects).toMatch(/\.untold-rise[\s\S]*animation: none/);
  });
});

describe("card page", () => {
  const open = async (revision?: string) =>
    render(
      await CardPage({
        params: Promise.resolve({ cardId: "x" }),
        searchParams: Promise.resolve({ revision }),
      }),
    );

  it("shows the claims with their kind, and where they came from, to the owner", async () => {
    state.card = cardFixture();
    await open();
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Folklore & Maps");
    expect(screen.getByText("Observed by an assistant, confirmed by you")).toBeInTheDocument();
    expect(screen.getByText("Inferred by an assistant, confirmed by you")).toBeInTheDocument();
    expect(screen.getAllByText("Where this came from")).toHaveLength(2);
    expect(screen.getByText("You wrote this yourself.")).toBeInTheDocument();
    expect(screen.getByText(/I keep coming back to folk tales\./)).toBeInTheDocument();
    expect(screen.getByText("Private. Only you can see this.")).toBeInTheDocument();
    expect(screen.getByRole("form", { name: "Edit this card" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Regenerate this card" })).toBeInTheDocument();
  });

  it("does not claim an inference is a fact", async () => {
    state.card = cardFixture();
    await open();
    const section = screen.getByRole("region", { name: "What this card says" });
    const maps = within(section).getByRole("heading", { name: "Maps" }).closest("li")!;
    expect(within(maps).getByText(/Inferred by an assistant/)).toBeInTheDocument();
    expect(within(maps).queryByText(/Observed/)).toBeNull();
  });

  it("warns when the card is out of date and says which claim changed", async () => {
    state.card = cardFixture({
      freshness: "outdated",
      claim_states: { [FOLKLORE]: "changed", "33333333-3333-4333-8333-333333333333": "removed" },
    });
    await open();
    expect(screen.getAllByText("Out of date").length).toBeGreaterThan(0);
    expect(screen.getByText("Changed in your identity since")).toBeInTheDocument();
    expect(screen.getByText("Removed from your identity")).toBeInTheDocument();
    expect(screen.getByText(/Regenerate it to bring it up to date/)).toBeInTheDocument();
  });

  it("lists the history as links and shows an old revision read-only", async () => {
    state.card = cardFixture({ revision: 2, version: 2 });
    state.revision = { ...history()[1], content: cardFixture().content } as CardRevision;
    await open("1");
    expect(screen.getByRole("status")).toHaveTextContent("revision 1, read-only");
    expect(screen.queryByRole("form", { name: "Edit this card" })).toBeNull();
    expect(screen.queryByRole("button", { name: /Regenerate|Delete/ })).toBeNull();
    const links = screen.getAllByRole("link", { name: /^Revision \d$/ });
    expect(links.map((l) => l.getAttribute("href"))).toEqual([
      "/app/studio/x",
      "/app/studio/x?revision=1",
    ]);
    expect(links[1]).toHaveAttribute("aria-current", "true");
  });

  it("says where the words came from", async () => {
    const c = cardFixture();
    c.content.title_source = "user";
    state.card = c;
    await open();
    expect(screen.getByText("Written by you")).toBeInTheDocument();
    expect(screen.getByText("Arranged from your claims")).toBeInTheDocument();
  });

  it("is a 404 for a card that is not there", async () => {
    state.notFound = true;
    await expect(open()).rejects.toThrow("NEXT_NOT_FOUND");
  });
});

// Static HTML of the real pages for the browser check (qa/cards-qa.mjs). Off unless asked for.
describe.runIf(process.env.UNTOLD_QA_HTML)("static pages for the browser check", () => {
  it("writes the gallery, an empty state and a card page", async () => {
    const dir = process.env.UNTOLD_QA_HTML as string;
    mkdirSync(dir, { recursive: true });
    const cards = [other(1, "Folklore & Maps"), other(2, "Night walks"), other(3, "Write a novel")];
    cards[1]!.freshness = "outdated";
    cards[2]!.content.art = {
      ...cards[2]!.content.art,
      palette: "ember",
      motif: "candle",
      composition: "ledger",
    };
    state.list = list({ cards });
    writeFileSync(`${dir}/gallery.html`, renderToStaticMarkup(await StudioPage()));
    state.list = list({ eligible_count: 1 });
    writeFileSync(`${dir}/empty.html`, renderToStaticMarkup(await StudioPage()));
    state.card = cardFixture({
      freshness: "outdated",
      claim_states: { [FOLKLORE]: "changed", "33333333-3333-4333-8333-333333333333": "current" },
    });
    writeFileSync(
      `${dir}/card.html`,
      renderToStaticMarkup(
        await CardPage({
          params: Promise.resolve({ cardId: "x" }),
          searchParams: Promise.resolve({}),
        }),
      ),
    );
  });
});
