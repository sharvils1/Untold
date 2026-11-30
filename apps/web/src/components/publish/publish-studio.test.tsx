import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { publicFixture } from "@/components/public/fixtures";
import type { PublishPreview, PublishState } from "@/lib/api/types";
import { PublishStudio, type PublishActions } from "./PublishStudio";

const state = (over: Partial<PublishState> = {}): PublishState => ({
  handle: "ghostwriter",
  published: false,
  published_at: null,
  revision: 1,
  url_path: "/u/ghostwriter",
  choices: {
    show_display_name: false,
    show_introduction: false,
    show_interests: false,
    card_ids: [],
    avatar_id: null,
  },
  cards: [
    { id: "c1", lens: "x", title: "Folklore", publishable: true, blocked_labels: [] },
    { id: "c2", lens: "x", title: "Maps", publishable: false, blocked_labels: ["Maps"] },
  ],
  avatars: [],
  max_cards: 6,
  display_name: "Ghost Writer",
  has_introduction: true,
  interest_count: 2,
  ...over,
});
const preview = (over: Partial<PublishPreview> = {}): PublishPreview => ({
  handle: "ghostwriter",
  body: publicFixture({ has_avatar: false }),
  preview_hash: "a".repeat(64),
  empty: false,
  can_publish: true,
  blocked_cards: [],
  avatar_unavailable: false,
  notes: [],
  withheld: { attributes: 2, cards: 1 },
  ...over,
});
function actions(over: Partial<PublishActions> = {}): PublishActions {
  return {
    setHandle: vi.fn(async () => ({ ok: true as const, value: state() })),
    preview: vi.fn(async () => ({ ok: true as const, value: preview() })),
    publish: vi.fn(async () => ({ ok: true as const, value: state({ published: true }) })),
    unpublish: vi.fn(async () => ({ ok: true as const, value: state() })),
    ...over,
  };
}

describe("PublishStudio", () => {
  it("is private by default: everything is off and nothing can be published before a preview", () => {
    render(<PublishStudio state={state()} actions={actions()} />);
    for (const box of screen.getAllByRole("checkbox")) expect(box).not.toBeChecked();
    expect(screen.queryByRole("button", { name: /^publish$/i })).toBeNull();
    expect(screen.getByRole("button", { name: /preview/i })).toBeEnabled();
  });

  it("asks for a handle first and shows nothing else", () => {
    render(<PublishStudio state={state({ handle: null, url_path: null })} actions={actions()} />);
    expect(screen.getByLabelText(/public address/i)).toBeInTheDocument();
    expect(screen.queryByRole("checkbox")).toBeNull();
  });

  it("disables cards that cannot be shown and says why", () => {
    render(<PublishStudio state={state()} actions={actions()} />);
    expect(screen.getByLabelText(/Maps/)).toBeDisabled();
    expect(screen.getByText(/make these public first: Maps/)).toBeInTheDocument();
    expect(screen.getByLabelText(/Folklore/)).toBeEnabled();
  });

  it("publishes only after a preview and an explicit confirmation of that preview", async () => {
    const a = actions();
    const user = userEvent.setup();
    render(<PublishStudio state={state()} actions={a} />);
    await user.click(screen.getByLabelText(/display name/i));
    await user.click(screen.getByRole("button", { name: /preview/i }));
    expect(await screen.findByRole("heading", { name: "Preview" })).toBeInTheDocument();
    const publish = screen.getByRole("button", { name: /^publish$/i });
    expect(publish).toBeDisabled();
    await user.click(screen.getByLabelText(/publish exactly this/i));
    await user.click(publish);
    await waitFor(() => expect(a.publish).toHaveBeenCalledTimes(1));
    expect(a.publish).toHaveBeenCalledWith(
      expect.objectContaining({ show_display_name: true, card_ids: [] }),
      "a".repeat(64),
    );
    expect(await screen.findByText("Your page is public.")).toBeInTheDocument();
  });

  it("drops the preview when a choice changes, so a stale preview cannot be confirmed", async () => {
    const user = userEvent.setup();
    render(<PublishStudio state={state()} actions={actions()} />);
    await user.click(screen.getByRole("button", { name: /preview/i }));
    await screen.findByRole("heading", { name: "Preview" });
    await user.click(screen.getByLabelText(/show my interests/i));
    expect(screen.queryByRole("heading", { name: "Preview" })).toBeNull();
  });

  it("cannot confirm a preview that cannot be published", async () => {
    const user = userEvent.setup();
    const a = actions({
      preview: vi.fn(async () => ({
        ok: true as const,
        value: preview({ empty: true, can_publish: false }),
      })),
    });
    render(<PublishStudio state={state()} actions={a} />);
    await user.click(screen.getByRole("button", { name: /preview/i }));
    expect(await screen.findByText(/nothing on the page/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/publish exactly this/i)).toBeDisabled();
  });

  it("shows a stale-preview error and requires a new preview", async () => {
    const user = userEvent.setup();
    const a = actions({
      publish: vi.fn(async () => ({
        ok: false as const,
        code: "stale",
        message: "What would be public changed.",
      })),
    });
    render(<PublishStudio state={state()} actions={a} />);
    await user.click(screen.getByRole("button", { name: /preview/i }));
    await user.click(await screen.findByLabelText(/publish exactly this/i));
    await user.click(screen.getByRole("button", { name: /^publish$/i }));
    expect(await screen.findByText("What would be public changed.")).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Preview" })).toBeNull();
  });

  it("locks the handle while published and unpublishes on request", async () => {
    const user = userEvent.setup();
    const a = actions();
    render(<PublishStudio state={state({ published: true })} actions={a} />);
    expect(screen.getByLabelText(/public address/i)).toBeDisabled();
    expect(screen.getByRole("link", { name: "/u/ghostwriter" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /unpublish now/i }));
    await waitFor(() => expect(a.unpublish).toHaveBeenCalled());
    expect(await screen.findByText(/no longer public/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /unpublish now/i })).toBeNull();
  });

  it("reports a taken handle", async () => {
    const user = userEvent.setup();
    const a = actions({
      setHandle: vi.fn(async () => ({
        ok: false as const,
        code: "taken",
        message: "That handle is taken.",
      })),
    });
    render(<PublishStudio state={state({ handle: null, url_path: null })} actions={a} />);
    await user.type(screen.getByLabelText(/public address/i), "ghostwriter");
    await user.click(screen.getByRole("button", { name: /claim/i }));
    expect(await screen.findByText("That handle is taken.")).toBeInTheDocument();
  });
});
