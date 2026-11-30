import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { IdentityAttribute } from "@/lib/api/types";
import type { IdentityActionResult } from "@/app/app/identity/actions";

const router = vi.hoisted(() => ({ replace: vi.fn(), push: vi.fn(), refresh: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => router }));

import { AttributeCard } from "./AttributeCard";
import { AttributeEditor } from "./AttributeEditor";
import { AuthorForm } from "./AuthorForm";
import { PromoteButton } from "./PromoteButton";
import { SaveVersion } from "./SaveVersion";

const attr = (over: Partial<IdentityAttribute> = {}): IdentityAttribute => ({
  id: "a1",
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
  source_count: 2,
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
  removed_at: null,
  ...over,
});

const ok: IdentityActionResult = { ok: true };
beforeEach(() => {
  router.replace.mockClear();
  router.refresh.mockClear();
});

describe("AttributeCard", () => {
  it("shows visibility as a word as well as an icon, and the basis and support", () => {
    render(<AttributeCard attribute={attr()} />);
    expect(screen.getByText("Private")).toBeInTheDocument();
    expect(screen.getByText("Stated")).toBeInTheDocument();
    expect(screen.getByText(/Backed by an assistant's reply, 80% confidence/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Inspect Folklore" })).toHaveAttribute(
      "href",
      "/app/identity/a1",
    );
  });

  it("separates what you wrote from what an assistant inferred", () => {
    const { rerender } = render(
      <AttributeCard
        attribute={attr({
          origin: "authored",
          basis: "user_stated",
          confidence: null,
          support: "authored",
        })}
      />,
    );
    expect(screen.getAllByText("Written by you").length).toBeGreaterThan(0);
    expect(screen.queryByText(/confidence/)).toBeNull();
    rerender(<AttributeCard attribute={attr({ basis: "inferred" })} />);
    expect(screen.getByText("Inferred")).toBeInTheDocument();
  });

  it("flags a statement whose source was rejected or deleted, and a public one", () => {
    const { rerender } = render(
      <AttributeCard attribute={attr({ support: "source_rejected", visibility: "public" })} />,
    );
    expect(screen.getByText("Public")).toBeInTheDocument();
    expect(screen.getAllByText("A source was rejected by you").length).toBeGreaterThan(0);
    rerender(<AttributeCard attribute={attr({ support: "source_deleted" })} />);
    expect(screen.getAllByText("Its source was deleted").length).toBeGreaterThan(0);
  });
});

describe("AttributeEditor", () => {
  function setup(a = attr(), results: Partial<Record<string, IdentityActionResult>> = {}) {
    const update = vi.fn(async () => results.update ?? ok);
    const remove = vi.fn(async () => results.remove ?? ok);
    const restore = vi.fn(async () => results.restore ?? ok);
    render(<AttributeEditor attribute={a} update={update} remove={remove} restore={restore} />);
    return { update, remove, restore };
  }

  it("saves new wording with the version it was opened at", async () => {
    const { update } = setup();
    expect(screen.getByRole("button", { name: "Save wording" })).toBeDisabled();
    fireEvent.change(screen.getByLabelText("Description"), {
      target: { value: "Reads folk tales nightly." },
    });
    fireEvent.click(screen.getByRole("button", { name: "Save wording" }));
    await waitFor(() => expect(update).toHaveBeenCalled());
    expect(update).toHaveBeenCalledWith("a1", {
      expected_version: 1,
      label: "Folklore",
      value: "Reads folk tales nightly.",
    });
    await waitFor(() => expect(router.refresh).toHaveBeenCalled());
  });

  it("will not save empty wording", () => {
    const { update } = setup();
    fireEvent.change(screen.getByLabelText("Label"), { target: { value: " " } });
    fireEvent.click(screen.getByRole("button", { name: "Save wording" }));
    expect(screen.getByRole("alert")).toHaveTextContent("need some text");
    expect(update).not.toHaveBeenCalled();
  });

  it("needs a confirmation that names the attribute before making it public", async () => {
    const { update } = setup();
    fireEvent.click(screen.getByRole("button", { name: "Make public…" }));
    expect(update).not.toHaveBeenCalled();
    expect(
      screen.getByRole("group", { name: "Confirm making Folklore public" }),
    ).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Yes, make “Folklore” public" }));
    await waitFor(() =>
      expect(update).toHaveBeenCalledWith("a1", {
        expected_version: 1,
        visibility: "public",
        confirm_public: true,
      }),
    );
  });

  it("can back out of making something public", () => {
    const { update } = setup();
    fireEvent.click(screen.getByRole("button", { name: "Make public…" }));
    fireEvent.click(screen.getByRole("button", { name: "Keep it private" }));
    expect(update).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Make public…" })).toBeInTheDocument();
  });

  it("offers no public control when the source is gone, and says why", () => {
    setup(attr({ support: "source_deleted" }));
    expect(screen.queryByRole("button", { name: "Make public…" })).toBeNull();
    expect(screen.getByText(/cannot be made public/)).toBeInTheDocument();
  });

  it("makes a public attribute private without a confirmation", async () => {
    const { update } = setup(attr({ visibility: "public" }));
    fireEvent.click(screen.getByRole("button", { name: "Make private" }));
    await waitFor(() =>
      expect(update).toHaveBeenCalledWith("a1", { expected_version: 1, visibility: "private" }),
    );
  });

  it("asks before removing", async () => {
    const { remove } = setup();
    fireEvent.click(screen.getByRole("button", { name: "Remove…" }));
    expect(remove).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Yes, remove “Folklore”" }));
    await waitFor(() => expect(remove).toHaveBeenCalledWith("a1", 1));
  });

  it("restores a removed attribute and offers nothing else", async () => {
    const { restore } = setup(attr({ status: "removed", version: 4 }));
    expect(screen.queryByRole("button", { name: "Save wording" })).toBeNull();
    expect(screen.queryByRole("button", { name: "Make public…" })).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: "Restore" }));
    await waitFor(() => expect(restore).toHaveBeenCalledWith("a1", 4));
  });

  it("shows a stale write honestly and reloads", async () => {
    setup(attr(), {
      update: {
        ok: false,
        code: "stale",
        message: "This changed somewhere else. Nothing was saved.",
      },
    });
    fireEvent.change(screen.getByLabelText("Label"), { target: { value: "Folk" } });
    fireEvent.click(screen.getByRole("button", { name: "Save wording" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Nothing was saved");
    expect(router.refresh).toHaveBeenCalled();
  });

  it("sends the user to sign in when the session has ended", async () => {
    setup(attr(), { remove: { ok: false, code: "unauthenticated", message: "x" } });
    fireEvent.click(screen.getByRole("button", { name: "Remove…" }));
    fireEvent.click(screen.getByRole("button", { name: /Yes, remove/ }));
    await waitFor(() =>
      expect(router.replace).toHaveBeenCalledWith("/sign-in?next=/app/identity/a1"),
    );
  });
});

describe("AuthorForm", () => {
  it("validates, sends the text and starts private", async () => {
    const author = vi.fn(async () => ({ ok: true }) as IdentityActionResult);
    render(<AuthorForm author={author} />);
    fireEvent.click(screen.getByRole("button", { name: "Add to my identity" }));
    expect(screen.getByRole("alert")).toBeInTheDocument();
    expect(author).not.toHaveBeenCalled();
    fireEvent.change(screen.getByLabelText("Label"), { target: { value: "Night walks" } });
    fireEvent.change(screen.getByLabelText("Description"), {
      target: { value: "Walks at night." },
    });
    fireEvent.click(screen.getByRole("button", { name: "Add to my identity" }));
    await waitFor(() =>
      expect(author).toHaveBeenCalledWith({
        category: "custom",
        label: "Night walks",
        value: "Walks at night.",
      }),
    );
    await waitFor(() => expect(router.refresh).toHaveBeenCalled());
    expect(screen.getByText(/It starts private/)).toBeInTheDocument();
  });

  it("shows the server's refusal", async () => {
    const author = vi.fn(
      async () =>
        ({
          ok: false,
          code: "invalid",
          message: "UNTOLD does not keep that.",
        }) as IdentityActionResult,
    );
    render(<AuthorForm author={author} />);
    fireEvent.change(screen.getByLabelText("Label"), { target: { value: "a" } });
    fireEvent.change(screen.getByLabelText("Description"), { target: { value: "b" } });
    fireEvent.click(screen.getByRole("button", { name: "Add to my identity" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("does not keep that");
  });
});

describe("PromoteButton", () => {
  it("is a two-step action and never promotes on the first click", async () => {
    const promote = vi.fn(async () => ok);
    render(
      <PromoteButton groupId="g1" runId="r1" decisionId={7} title="Folklore" promote={promote} />,
    );
    fireEvent.click(screen.getByRole("button", { name: "Add to my identity…" }));
    expect(promote).not.toHaveBeenCalled();
    expect(screen.getByText(/It starts private/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Yes, add it" }));
    await waitFor(() =>
      expect(promote).toHaveBeenCalledWith({
        group_id: "g1",
        run_id: "r1",
        decision_id: 7,
        confirm: true,
      }),
    );
  });

  it("shows why it failed and reloads when the comparison is stale", async () => {
    const promote = vi.fn(
      async () =>
        ({
          ok: false,
          code: "stale",
          message: "Compare again. Nothing was added.",
        }) as IdentityActionResult,
    );
    render(<PromoteButton groupId="g" runId="r" decisionId={1} title="T" promote={promote} />);
    fireEvent.click(screen.getByRole("button", { name: "Add to my identity…" }));
    fireEvent.click(screen.getByRole("button", { name: "Yes, add it" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Nothing was added");
    expect(router.refresh).toHaveBeenCalled();
  });
});

describe("SaveVersion", () => {
  it("saves at the revision it was shown at and says when nothing changed", async () => {
    const save = vi.fn(async () => ({ ok: true, status: "unchanged" }) as IdentityActionResult);
    render(<SaveVersion revision={5} save={save} />);
    fireEvent.click(screen.getByRole("button", { name: "Save this version" }));
    await waitFor(() => expect(save).toHaveBeenCalledWith(5));
    expect(await screen.findByRole("status")).toHaveTextContent("Nothing has changed");
  });

  it("reports a stale identity as an error", async () => {
    const save = vi.fn(
      async () =>
        ({ ok: false, code: "stale", message: "Your identity changed." }) as IdentityActionResult,
    );
    render(<SaveVersion revision={1} save={save} />);
    fireEvent.click(screen.getByRole("button", { name: "Save this version" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Your identity changed.");
  });
});
