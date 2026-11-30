import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { Discovery } from "@/lib/api/types";

const router = vi.hoisted(() => ({ replace: vi.fn(), push: vi.fn(), refresh: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => router }));

import { DiscoveryCard } from "./DiscoveryCard";

const base: Discovery = {
  id: "d1",
  attr_id: "interest-folklore",
  category: "interest",
  label: "Folklore",
  value: "Likes reading folk tales.",
  original_label: "Folklore",
  original_value: "Likes reading folk tales.",
  basis: "explicit",
  confidence: 0.9,
  status: "proposed",
  visibility: "private",
  evidence: [
    { provider: "claude", kind: "quote", text: "I love old folk tales." },
    { provider: "claude", kind: "inference", text: "Probably reads often." },
  ],
  source: {
    provider: "claude",
    extraction_id: "11111111-2222-4333-8444-555555555555",
    chunk_index: 2,
    chunk_total: 3,
    imported_at: "2026-01-01T12:00:00Z",
  },
  conflict: false,
};

function setup(over: Partial<Discovery> = {}, result: unknown = { ok: true }) {
  const decide = vi.fn(async () => result as never);
  render(<DiscoveryCard discovery={{ ...base, ...over }} providerLabel="Claude" decide={decide} />);
  return decide;
}

beforeEach(() => vi.clearAllMocks());

describe("DiscoveryCard (server action faked)", () => {
  it("labels a stated discovery as proposed by the provider, private, with confidence", () => {
    setup();
    expect(screen.getByText("Stated")).toBeInTheDocument();
    expect(screen.getByText("Proposed by Claude")).toBeInTheDocument();
    expect(screen.getByText("Private")).toBeInTheDocument();
    expect(screen.getByText(/Confidence 90%/)).toBeInTheDocument();
  });

  it("never presents an inferred discovery as a confirmed fact", () => {
    setup({ basis: "inferred", evidence: [{ provider: "claude", kind: "inference", text: "t" }] });
    expect(screen.getAllByText("Inferred")[0]).toHaveClass("rounded-pill");
    expect(screen.queryByText("Confirmed by you")).toBeNull();
    expect(screen.getByText(/Not a confirmed fact/)).toBeInTheDocument();
  });

  it("keeps the inferred label after the user confirms it", () => {
    setup({ basis: "inferred", status: "confirmed" });
    expect(screen.getAllByText("Inferred")[0]).toHaveClass("rounded-pill");
    expect(screen.getByText("Confirmed by you")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Confirm" })).toBeNull();
  });

  it("offers provenance: part, extraction and each piece of evidence by kind", () => {
    setup();
    const details = screen.getByText("Where this came from").closest("details")!;
    expect(details).toHaveTextContent("part 2 of 3");
    expect(details).toHaveTextContent("Extraction 11111111");
    expect(within(details).getByText("Your words")).toBeInTheDocument();
    expect(within(details).getByText("I love old folk tales.")).toBeInTheDocument();
    expect(within(details).getByText("Inferred")).toBeInTheDocument();
  });

  it("confirms and refreshes", async () => {
    const decide = setup();
    fireEvent.click(screen.getByRole("button", { name: "Confirm" }));
    await waitFor(() => expect(router.refresh).toHaveBeenCalled());
    expect(decide).toHaveBeenCalledWith("d1", { action: "confirm" });
  });

  it("rejects", async () => {
    const decide = setup();
    fireEvent.click(screen.getByRole("button", { name: "Reject" }));
    await waitFor(() => expect(decide).toHaveBeenCalledWith("d1", { action: "reject" }));
  });

  it("edits with both fields and cancels without sending", async () => {
    const decide = setup();
    fireEvent.click(screen.getByRole("button", { name: "Edit" }));
    fireEvent.change(screen.getByLabelText("Label"), { target: { value: "Fairy tales" } });
    fireEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(decide).not.toHaveBeenCalled();
    expect(screen.getByRole("heading", { name: "Folklore" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Edit" }));
    fireEvent.change(screen.getByLabelText("Label"), { target: { value: "Fairy tales" } });
    fireEvent.change(screen.getByLabelText("Description"), { target: { value: "Loves them." } });
    fireEvent.click(screen.getByRole("button", { name: "Save edit" }));
    await waitFor(() =>
      expect(decide).toHaveBeenCalledWith("d1", {
        action: "edit",
        label: "Fairy tales",
        value: "Loves them.",
      }),
    );
  });

  it("refuses an empty edit locally", async () => {
    const decide = setup();
    fireEvent.click(screen.getByRole("button", { name: "Edit" }));
    fireEvent.change(screen.getByLabelText("Label"), { target: { value: "  " } });
    fireEvent.click(screen.getByRole("button", { name: "Save edit" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("need some text");
    expect(decide).not.toHaveBeenCalled();
  });

  it("shows the server's reason and stays in edit mode when an edit is refused", async () => {
    setup({}, { ok: false, code: "invalid", message: "Label must be at most 80 characters." });
    fireEvent.click(screen.getByRole("button", { name: "Edit" }));
    fireEvent.change(screen.getByLabelText("Label"), { target: { value: "x" } });
    fireEvent.click(screen.getByRole("button", { name: "Save edit" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("at most 80");
    expect(screen.getByRole("button", { name: "Save edit" })).toBeInTheDocument();
  });

  it("shows the original wording of an edited discovery", () => {
    setup({ status: "edited", label: "Fairy tales", value: "Loves them." });
    expect(screen.getByText("Edited by you")).toBeInTheDocument();
    expect(screen.getByText(/Originally proposed as/)).toHaveTextContent(
      "Likes reading folk tales.",
    );
  });

  it("keeps a rejected discovery visible and restorable", async () => {
    const decide = setup({ status: "rejected" });
    expect(screen.getByText("Rejected by you")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Reject" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Restore and confirm" }));
    await waitFor(() => expect(decide).toHaveBeenCalledWith("d1", { action: "confirm" }));
  });

  it("flags a conflict", () => {
    setup({ conflict: true });
    expect(screen.getByText("Conflicts with another statement")).toBeInTheDocument();
  });

  it("reports a failed decision and leaves the buttons usable", async () => {
    setup(
      {},
      { ok: false, code: "unavailable", message: "The mirror cannot be reached. Try again." },
    );
    fireEvent.click(screen.getByRole("button", { name: "Confirm" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("cannot be reached");
    expect(screen.getByRole("button", { name: "Confirm" })).toBeEnabled();
    expect(router.refresh).not.toHaveBeenCalled();
  });

  it("sends signed-out users to sign in", async () => {
    setup({}, { ok: false, code: "unauthenticated", message: "x" });
    fireEvent.click(screen.getByRole("button", { name: "Confirm" }));
    await waitFor(() =>
      expect(router.replace).toHaveBeenCalledWith(expect.stringContaining("/sign-in?next=")),
    );
  });
});
