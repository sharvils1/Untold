import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import type { ReconGroup } from "@/lib/api/types";

const router = vi.hoisted(() => ({ replace: vi.fn(), push: vi.fn(), refresh: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => router }));

import { GroupCard } from "./GroupCard";

const group = (action: string | null): ReconGroup => ({
  id: "g1",
  group_key: "interest/folklore",
  kind: "agreement",
  category: "interest",
  basis: "explicit",
  confidence: 0.8,
  independent_providers: 2,
  ambiguity: [],
  reason: "Two sources say the same thing.",
  proposed: { discovery_id: "c1", label: "Folklore", value: "Likes folk tales." },
  claims: [
    {
      discovery_id: "c1",
      extraction_id: "e1",
      provider: "claude",
      label: "Folklore",
      value: "Likes folk tales.",
      basis: "explicit",
      confidence: 0.8,
      discovery_status: "proposed",
      evidence: [{ provider: "claude", kind: "quote", text: "Mentioned folk tales." }],
    },
  ],
  not_mentioned_by: [],
  decision: action
    ? {
        id: 9,
        action: action as never,
        chosen_discovery_ids: ["c1"],
        label: null,
        value: null,
        decided_at: "2026-01-01T00:00:00Z",
      }
    : null,
  previous_decision_outdated: false,
});

function setup(g: ReconGroup, promoted: number[] = []) {
  render(
    <GroupCard
      group={g}
      runId="r1"
      labels={{ claude: "Claude" }}
      decide={vi.fn()}
      promote={vi.fn()}
      promotedDecisionIds={promoted}
    />,
  );
}

describe("GroupCard promotion", () => {
  it("offers no way into the identity before a decision", () => {
    setup(group(null));
    expect(screen.queryByRole("button", { name: /Add to my identity/ })).toBeNull();
  });

  it.each(["reject", "defer"])("offers nothing after a %s decision", (action) => {
    setup(group(action));
    expect(screen.queryByRole("button", { name: /Add to my identity/ })).toBeNull();
  });

  it.each(["accept", "edit", "keep_multiple"])("offers the explicit step after %s", (action) => {
    setup(group(action));
    expect(screen.getByRole("button", { name: "Add to my identity…" })).toBeInTheDocument();
  });

  it("shows what already happened instead of offering it again", () => {
    setup(group("accept"), [9]);
    expect(screen.queryByRole("button", { name: /Add to my identity/ })).toBeNull();
    expect(screen.getByText(/This is in your identity/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "See your identity" })).toHaveAttribute(
      "href",
      "/app/identity",
    );
  });
});
