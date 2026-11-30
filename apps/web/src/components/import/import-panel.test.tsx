import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { ImportActionResult } from "@/lib/extraction/types";

const router = vi.hoisted(() => ({ replace: vi.fn(), push: vi.fn(), refresh: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => router }));

import { ImportPanel } from "./ImportPanel";

const EID = "11111111-2222-4333-8444-555555555555";
const status = (received: number[], total = 3) => ({
  extraction_id: EID,
  provider: "claude",
  total,
  received,
  missing: Array.from({ length: total }, (_, i) => i + 1).filter((n) => !received.includes(n)),
  complete: received.length === total,
});

function setup(result: ImportActionResult | Error) {
  const action = vi.fn(async () => {
    if (result instanceof Error) throw result;
    return result;
  });
  render(<ImportPanel provider="claude" providerLabel="Claude" importResponse={action} />);
  return action;
}
const paste = (text: string) =>
  fireEvent.change(screen.getByLabelText(/The assistant's reply/), { target: { value: text } });
const submit = () => fireEvent.click(screen.getByRole("button", { name: "Read the reply" }));

beforeEach(() => vi.clearAllMocks());

describe("ImportPanel (server action faked: tests the interface, not the API)", () => {
  it("explains the steps and does not call the server with nothing pasted", async () => {
    const action = setup({ ok: false, code: "x", message: "x" });
    expect(screen.getAllByRole("listitem").length).toBeGreaterThanOrEqual(3);
    submit();
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Paste the assistant's reply first.",
    );
    expect(action).not.toHaveBeenCalled();
  });

  it("sends the provider and text, then opens the review when the reply is complete", async () => {
    const action = setup({
      ok: true, status: "imported", chunkIndex: 1, extraction: status([1], 1),
      discoveriesAdded: 2, warnings: [],
    }); // prettier-ignore
    paste("{ }");
    submit();
    await waitFor(() => expect(router.push).toHaveBeenCalledWith(`/app/review/${EID}`));
    expect(action).toHaveBeenCalledWith("claude", "{ }");
  });

  it("shows which parts are missing when the reply is incomplete, and clears the box", async () => {
    setup({
      ok: true, status: "imported", chunkIndex: 1, extraction: status([1]),
      discoveriesAdded: 1, warnings: [],
    }); // prettier-ignore
    paste("part one");
    submit();
    expect(await screen.findByRole("heading", { name: "More parts to come" })).toBeInTheDocument();
    const progress = screen.getByRole("list", { name: "Parts of the reply" });
    expect(within(progress).getByText("Part 1 of 3: received")).toBeInTheDocument();
    expect(within(progress).getByText("Part 2 of 3: missing")).toBeInTheDocument();
    expect(screen.getByText(/not complete\. Paste part 2, 3/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Review what has arrived" })).toHaveAttribute(
      "href",
      `/app/review/${EID}`,
    );
    expect(router.push).not.toHaveBeenCalled();
    expect(screen.getByLabelText(/The assistant's reply/)).toHaveValue("");
  });

  it("says so when a part was already imported and adds nothing", async () => {
    setup({
      ok: true, status: "already_imported", chunkIndex: 1, extraction: status([1]),
      discoveriesAdded: 0, warnings: [],
    }); // prettier-ignore
    paste("again");
    submit();
    expect(
      await screen.findByRole("heading", { name: "You already pasted this part" }),
    ).toBeInTheDocument();
    expect(screen.getByText("Nothing was added a second time.")).toBeInTheDocument();
  });

  it("does not hide warnings: a complete reply with changes waits for the user", async () => {
    setup({
      ok: true, status: "imported", chunkIndex: 1, extraction: status([1], 1), discoveriesAdded: 1,
      warnings: [{ code: "dropped_sensitive", attribute_id: "trait-x", message: "Left out: private topic." }],
    }); // prettier-ignore
    paste("x");
    submit();
    expect(await screen.findByText(/trait-x: Left out/)).toBeInTheDocument();
    expect(router.push).not.toHaveBeenCalled();
    expect(screen.getByRole("link", { name: "Open your reflection" })).toBeInTheDocument();
  });

  it("lists validation problems in plain language with locations, keeping the pasted text", async () => {
    setup({
      ok: false, code: "invalid_document", message: "The response does not match the UNTOLD format.",
      details: [{ path: "/attributes/1/confidence", message: "must be at most 1" }],
    }); // prettier-ignore
    paste("bad");
    submit();
    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent("does not match the UNTOLD format");
    expect(alert).toHaveTextContent("Discovery 2, confidence must be at most 1");
    expect(screen.getByLabelText(/The assistant's reply/)).toHaveValue("bad");
    expect(screen.getByLabelText(/The assistant's reply/)).toHaveAttribute("aria-invalid", "true");
  });

  it("shows server errors without internals and survives a thrown action", async () => {
    setup(new Error("network"));
    paste("x");
    submit();
    expect(await screen.findByRole("alert")).toHaveTextContent("could not be reached");
    expect(screen.getByRole("button", { name: "Read the reply" })).toBeEnabled();
  });

  it("sends signed-out users to sign in and back to this page", async () => {
    setup({ ok: false, code: "unauthenticated", message: "Your session has ended." });
    paste("x");
    submit();
    await waitFor(() =>
      expect(router.replace).toHaveBeenCalledWith("/sign-in?next=/app/summon/claude/import"),
    );
  });

  it("disables the button while reading", async () => {
    let release!: (v: ImportActionResult) => void;
    const action = vi.fn(() => new Promise<ImportActionResult>((r) => (release = r)));
    render(<ImportPanel provider="claude" providerLabel="Claude" importResponse={action} />);
    paste("x");
    submit();
    expect(await screen.findByRole("button", { name: "Reading the reply" })).toBeDisabled();
    release({ ok: false, code: "x", message: "done" });
    await screen.findByRole("alert");
  });
});
