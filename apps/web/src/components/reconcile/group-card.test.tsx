import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { ReconClaim, ReconGroup } from "@/lib/api/types";
import type { ReconActionResult } from "@/lib/extraction/types";

const router = vi.hoisted(() => ({ replace: vi.fn(), push: vi.fn(), refresh: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => router }));

import { GroupCard } from "./GroupCard";

const labels = { claude: "Claude", chatgpt: "ChatGPT" };

const claim = (id: string, provider: string, value: string, over: Partial<ReconClaim> = {}) => ({
  discovery_id: id,
  extraction_id: `ex-${provider}`,
  provider,
  label: "Crowds",
  value,
  basis: "explicit" as const,
  confidence: 0.7,
  discovery_status: "proposed" as const,
  evidence: [{ provider, kind: "observation" as const, text: `Evidence from ${provider}.` }],
  ...over,
});

const group = (over: Partial<ReconGroup> = {}): ReconGroup => ({
  id: "g1",
  group_key: "personality_trait/crowds",
  kind: "contradiction",
  category: "personality_trait",
  basis: "explicit",
  confidence: null,
  independent_providers: 2,
  ambiguity: [],
  reason: "Sources say things that cannot both be true.",
  proposed: null,
  claims: [
    claim("c1", "claude", "Enjoys large crowds."),
    claim("c2", "chatgpt", "Does not enjoy large crowds."),
  ],
  not_mentioned_by: [],
  decision: null,
  previous_decision_outdated: false,
  ...over,
});

function setup(g: ReconGroup, result: ReconActionResult = { ok: true }) {
  const decide = vi.fn(async () => result);
  render(<GroupCard group={g} runId="run1" labels={labels} decide={decide} />);
  return decide;
}

beforeEach(() => {
  router.replace.mockClear();
  router.refresh.mockClear();
});

describe("GroupCard", () => {
  it("shows each source's claim with provider, basis, confidence and evidence", () => {
    setup(group());
    expect(screen.getByText("Conflict")).toBeInTheDocument();
    expect(screen.getByText("Enjoys large crowds.")).toBeInTheDocument();
    expect(screen.getByText("Does not enjoy large crowds.")).toBeInTheDocument();
    expect(screen.getAllByText(/Stated, 70% confidence/)).toHaveLength(2);
    expect(screen.getByText("Evidence from Claude")).toBeInTheDocument();
    expect(screen.getByText("Evidence from chatgpt.")).toBeInTheDocument();
    expect(screen.getByText("Private")).toBeInTheDocument();
  });

  it("never picks a side for the user: accept needs one tick, keep needs two", async () => {
    const decide = setup(group());
    const accept = screen.getByRole("button", { name: "Accept selected" });
    const keep = screen.getByRole("button", { name: "Keep selected together" });
    expect(accept).toBeDisabled();
    expect(keep).toBeDisabled();
    fireEvent.click(screen.getByRole("checkbox", { name: /Enjoys large crowds/ }));
    expect(accept).toBeEnabled();
    expect(keep).toBeDisabled();
    fireEvent.click(screen.getByRole("checkbox", { name: /Does not enjoy/ }));
    expect(accept).toBeDisabled();
    expect(keep).toBeEnabled();
    fireEvent.click(keep);
    await waitFor(() =>
      expect(decide).toHaveBeenCalledWith("g1", {
        run_id: "run1",
        action: "keep_multiple",
        expected_decision_id: null,
        chosen_discovery_ids: ["c1", "c2"],
      }),
    );
    await waitFor(() => expect(router.refresh).toHaveBeenCalled());
  });

  it("sends the decision the user last saw so a stale view cannot overwrite a newer one", async () => {
    const decide = setup(
      group({
        decision: {
          id: 41,
          action: "defer",
          chosen_discovery_ids: [],
          label: null,
          value: null,
          decided_at: "2026-01-01T00:00:00Z",
        },
      }),
    );
    expect(screen.getByText("Deciding later")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Reject" }));
    await waitFor(() =>
      expect(decide).toHaveBeenCalledWith("g1", {
        run_id: "run1",
        action: "reject",
        expected_decision_id: 41,
      }),
    );
  });

  it("agreement offers the proposal as is, without checkboxes", async () => {
    const decide = setup(
      group({
        kind: "agreement",
        confidence: 0.8,
        proposed: { discovery_id: "c1", label: "Crowds", value: "Likes crowds." },
        claims: [claim("c1", "claude", "Likes crowds."), claim("c2", "chatgpt", "Likes crowds!")],
      }),
    );
    expect(screen.queryByRole("checkbox")).toBeNull();
    expect(screen.getByText(/proposed wording/)).toBeInTheDocument();
    expect(screen.getByText(/Combined confidence 80%/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Accept this" }));
    await waitFor(() =>
      expect(decide).toHaveBeenCalledWith("g1", expect.objectContaining({ action: "accept" })),
    );
  });

  it("states that silence is not disagreement", () => {
    setup(
      group({
        kind: "unique",
        claims: [claim("c1", "claude", "Collects maps.")],
        not_mentioned_by: [{ provider: "chatgpt", extraction_id: "ex-chatgpt" }],
      }),
    );
    expect(
      screen.getByText(/Not mentioned by ChatGPT\. Silence is not disagreement\./),
    ).toBeInTheDocument();
    expect(screen.queryByText("Conflict")).toBeNull();
  });

  it("labels inferred and low-confidence groups instead of presenting them as fact", () => {
    setup(
      group({
        kind: "unique",
        basis: "inferred",
        ambiguity: ["inferred_only", "low_confidence"],
        claims: [
          claim("c1", "claude", "Probably a night owl.", { basis: "inferred", confidence: 0.3 }),
        ],
      }),
    );
    expect(screen.getByText("Only inferred")).toBeInTheDocument();
    expect(screen.getByText("Low confidence")).toBeInTheDocument();
    expect(screen.getByText(/Inferred, 30% confidence/)).toBeInTheDocument();
  });

  it("saving an edit sends only the user's own text", async () => {
    const decide = setup(group());
    fireEvent.click(screen.getByRole("button", { name: "Write my own" }));
    fireEvent.change(screen.getByLabelText("Your label"), { target: { value: "Crowds" } });
    fireEvent.change(screen.getByLabelText("Your description"), {
      target: { value: "Fine in small doses." },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save my version" }));
    await waitFor(() =>
      expect(decide).toHaveBeenCalledWith("g1", {
        run_id: "run1",
        action: "edit",
        expected_decision_id: null,
        label: "Crowds",
        value: "Fine in small doses.",
      }),
    );
  });

  it("refuses an empty edit locally", () => {
    const decide = setup(group());
    fireEvent.click(screen.getByRole("button", { name: "Write my own" }));
    fireEvent.change(screen.getByLabelText("Your description"), { target: { value: " " } });
    fireEvent.click(screen.getByRole("button", { name: "Save my version" }));
    expect(screen.getByRole("alert")).toHaveTextContent("need some text");
    expect(decide).not.toHaveBeenCalled();
  });

  it("explains a decision and says it is not yet an identity", () => {
    setup(
      group({
        decision: {
          id: 1,
          action: "accept",
          chosen_discovery_ids: ["c1"],
          label: null,
          value: null,
          decided_at: "2026-01-01T00:00:00Z",
        },
      }),
    );
    const status = screen.getByText(/You accepted Claude's wording/);
    expect(status).toHaveTextContent("not yet part of an identity card");
  });

  it("tells the user when an earlier decision no longer applies", () => {
    setup(group({ previous_decision_outdated: true }));
    expect(screen.getByText(/no longer applies/)).toBeInTheDocument();
  });

  it("a stale refusal shows the message and refreshes the page", async () => {
    setup(group(), { ok: false, code: "stale", message: "Reconcile again. Nothing was saved." });
    fireEvent.click(screen.getByRole("button", { name: "Decide later" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Nothing was saved");
    expect(router.refresh).toHaveBeenCalled();
  });

  it("sends the user to sign in when the session ended", async () => {
    setup(group(), { ok: false, code: "unauthenticated", message: "x" });
    fireEvent.click(screen.getByRole("button", { name: "Decide later" }));
    await waitFor(() =>
      expect(router.replace).toHaveBeenCalledWith("/sign-in?next=/app/reconcile"),
    );
  });

  it("is operable by keyboard: checkbox, then button", async () => {
    const decide = setup(group());
    const box = screen.getByRole("checkbox", { name: /Enjoys large crowds/ });
    box.focus();
    fireEvent.click(box); // Space on a focused checkbox is a click
    const accept = screen.getByRole("button", { name: "Accept selected" });
    accept.focus();
    expect(accept).toHaveFocus();
    fireEvent.click(accept);
    await waitFor(() => expect(decide).toHaveBeenCalled());
    expect(
      within(screen.getByLabelText(/Comparison: Crowds/)).getAllByRole("button").length,
    ).toBeGreaterThan(3);
  });
});
