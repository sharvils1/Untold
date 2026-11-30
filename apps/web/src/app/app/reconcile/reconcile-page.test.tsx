import { render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { ReconGroup, ReconciliationView } from "@/lib/api/types";

const state = vi.hoisted(() => ({ view: null as unknown }));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: vi.fn(), push: vi.fn(), refresh: vi.fn() }),
  redirect: vi.fn(),
  notFound: vi.fn(),
}));
vi.mock("@/lib/api/client", () => ({
  ApiError: class extends Error {},
  api: {
    getReconciliation: async () => state.view,
    getIdentity: async () => ({ revision: 0, attributes: [], removed: [], latest_snapshot: null }),
    getProviders: async () => [
      { id: "claude", label: "Claude", summary: "" },
      { id: "chatgpt", label: "ChatGPT", summary: "" },
    ],
  },
}));
vi.mock("./actions", () => ({ reconcileAction: vi.fn(), decideGroupAction: vi.fn() }));
vi.mock("../identity/actions", () => ({ promoteAction: vi.fn() }));

import ReconcilePage from "./page";

const empty = {
  contradiction: 0,
  variation: 0,
  agreement: 0,
  unique: 0,
  decided: 0,
  deferred: 0,
  undecided: 0,
};
const run = {
  id: "r1", version: 2, algorithm_version: "1", source_count: 2, observation_count: 3,
  created_at: "2026-01-01T00:00:00Z",
}; // prettier-ignore

const g = (id: string, kind: ReconGroup["kind"], label: string): ReconGroup => ({
  id, group_key: `interest/${id}`, kind, category: "interest", basis: "explicit",
  confidence: kind === "agreement" || kind === "unique" ? 0.7 : null,
  independent_providers: 1, ambiguity: [], reason: "why", 
  proposed: kind === "agreement" || kind === "unique" ? { discovery_id: `${id}-1`, label, value: "v" } : null,
  claims: [{
    discovery_id: `${id}-1`, extraction_id: "e1", provider: "claude", label, value: "v",
    basis: "explicit", confidence: 0.7, discovery_status: "proposed",
    evidence: [{ provider: "claude", kind: "observation", text: "t" }],
  }],
  not_mentioned_by: [], decision: null, previous_decision_outdated: false,
}); // prettier-ignore

const view = (over: Partial<ReconciliationView> = {}): ReconciliationView => ({
  run, stale: false, eligible_observations: 3, sources: [
    { extraction_id: "e1", provider: "claude", complete: true },
    { extraction_id: "e2", provider: "chatgpt", complete: true },
  ], single_source: false, summary: { ...empty, undecided: 3 }, groups: [], ...over,
}); // prettier-ignore

async function renderPage(v: ReconciliationView) {
  state.view = v;
  render(await ReconcilePage());
}

beforeEach(() => {
  document.body.innerHTML = "";
});

describe("reconcile page (API faked)", () => {
  it("is honest when there is nothing to compare", async () => {
    await renderPage(view({ run: null, eligible_observations: 0, sources: [], groups: [] }));
    expect(screen.getByText("Nothing to compare yet")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Compare/ })).toBeNull();
  });

  it("offers to compare before any run exists, and shows no groups", async () => {
    await renderPage(view({ run: null }));
    expect(screen.getByRole("button", { name: "Compare what I have" })).toBeInTheDocument();
    expect(screen.queryByRole("region")).toBeNull();
  });

  it("a stale run is not shown as current and asks to compare again", async () => {
    await renderPage(view({ stale: true, groups: [g("x", "unique", "X")] }));
    expect(screen.getByText("Your discoveries have changed")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Compare again" })).toBeInTheDocument();
    expect(screen.queryByText("X")).toBeNull();
  });

  it("orders groups: conflicts, described differently, agreement, one source", async () => {
    await renderPage(
      view({
        groups: [
          g("a", "contradiction", "A"),
          g("b", "variation", "B"),
          g("c", "agreement", "C"),
          g("d", "unique", "D"),
        ],
      }),
    );
    const names = screen.getAllByRole("heading", { level: 2 }).map((h) => h.textContent);
    expect(names).toEqual([
      "Conflicts",
      "Described differently",
      "Agreement",
      "Mentioned by one source",
    ]);
    expect(
      within(screen.getByRole("region", { name: "Conflicts" })).getByText("A"),
    ).toBeInTheDocument();
    expect(screen.getByText(/0 decided/)).toBeInTheDocument();
  });

  it("says a second perspective is needed when only one source exists", async () => {
    await renderPage(view({ single_source: true, groups: [g("d", "unique", "D")] }));
    expect(screen.getByText("One source so far")).toBeInTheDocument();
    expect(screen.getByText(/Agreement needs a second perspective/)).toBeInTheDocument();
    expect(screen.queryByRole("region", { name: "Agreement" })).toBeNull();
  });
});
