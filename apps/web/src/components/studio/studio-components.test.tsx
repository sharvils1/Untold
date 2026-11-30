import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { StudioActionResult } from "@/app/app/studio/actions";
import { cardFixture } from "./fixtures";

const nav = vi.hoisted(() => ({ replace: vi.fn(), push: vi.fn(), refresh: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => nav }));
const exporter = vi.hoisted(() => ({ exportPng: vi.fn(), exportSvg: vi.fn() }));
vi.mock("@/lib/studio/export", () => exporter);

import { CardControls } from "./CardControls";
import { CardView } from "./CardView";
import { CardViewer } from "./CardViewer";
import { GenerateCards } from "./GenerateCards";

const ok = (extra: Partial<Extract<StudioActionResult, { ok: true }>> = {}) =>
  Promise.resolve({ ok: true, ...extra } as StudioActionResult);

beforeEach(() => {
  vi.clearAllMocks();
});

describe("CardView", () => {
  it("is an image with a title and description naming each claim and its kind", () => {
    render(<CardView content={cardFixture().content} />);
    const img = screen.getByRole("img", { name: /^Folklore & Maps/ });
    expect(img).toBeInTheDocument();
    expect(img.querySelector("desc")?.textContent).toContain("Maps (inferred)");
    expect(img.querySelector("desc")?.textContent).toContain("Folklore (observed)");
  });

  it("escapes hostile text instead of injecting it", () => {
    const card = cardFixture();
    card.content.title = `<img src=x onerror=alert(1)>`;
    const { container } = render(<CardView content={card.content} />);
    expect(container.querySelector("img")).toBeNull();
    expect(container.querySelector("script")).toBeNull();
    expect(container.innerHTML).toContain("&lt;img");
  });

  it("scales to its container and keeps no fixed pixel size", () => {
    const { container } = render(<CardView content={cardFixture().content} />);
    const svg = container.querySelector("svg");
    expect(svg?.getAttribute("viewBox")).toBe("0 0 900 1260");
    expect(svg?.hasAttribute("width")).toBe(false);
    expect(container.firstElementChild?.className).toContain("[&>svg]:w-full");
  });
});

describe("CardViewer", () => {
  it("offers three shapes by keyboard and redraws in the chosen one", async () => {
    const user = userEvent.setup();
    const { container } = render(<CardViewer content={cardFixture().content} />);
    const group = screen.getByRole("group", { name: "Shape of the card" });
    expect(group).toBeInTheDocument();
    const radios = screen.getAllByRole("radio");
    expect(radios.map((r) => (r as HTMLInputElement).value)).toEqual([
      "portrait",
      "square",
      "story",
    ]);
    expect(radios[0]).toBeChecked();
    await user.tab();
    await user.keyboard("{ArrowRight}");
    expect(radios[1]).toBeChecked();
    expect(container.querySelector("svg")?.getAttribute("viewBox")).toBe("0 0 1080 1080");
    await user.keyboard("{ArrowRight}");
    expect(container.querySelector("svg")?.getAttribute("viewBox")).toBe("0 0 1080 1920");
  });

  it("exports the chosen shape and says what it saved", async () => {
    const user = userEvent.setup();
    exporter.exportPng.mockResolvedValue("untold-folklore-maps-portrait.png");
    exporter.exportSvg.mockReturnValue("untold-folklore-maps-portrait.svg");
    render(<CardViewer content={cardFixture().content} />);
    await user.click(screen.getByRole("button", { name: /PNG/ }));
    expect(exporter.exportPng).toHaveBeenCalledWith(expect.anything(), "portrait");
    expect(await screen.findByRole("status")).toHaveTextContent(
      "untold-folklore-maps-portrait.png",
    );
    await user.click(screen.getByRole("radio", { name: "Square" }));
    await user.click(screen.getByRole("button", { name: /SVG/ }));
    expect(exporter.exportSvg).toHaveBeenCalledWith(expect.anything(), "square");
  });

  it("tells the truth when the image cannot be made", async () => {
    const user = userEvent.setup();
    exporter.exportPng.mockRejectedValue(new Error("This browser cannot draw the card."));
    render(<CardViewer content={cardFixture().content} />);
    await user.click(screen.getByRole("button", { name: /PNG/ }));
    expect(await screen.findByRole("alert")).toHaveTextContent("cannot draw");
  });

  it("offers nothing that is not built: no share, publish or artwork controls", () => {
    render(<CardViewer content={cardFixture().content} />);
    expect(screen.queryByRole("button", { name: /share|publish|public|generate art/i })).toBeNull();
  });

  it("has a visible focus ring rule on the shape choice", () => {
    const { container } = render(<CardViewer content={cardFixture().content} />);
    const label = container.querySelector("fieldset label");
    expect(label?.className).toContain("has-[:focus-visible]:outline");
  });
});

describe("GenerateCards", () => {
  it("sends the identity revision it was given and reports how many were made", async () => {
    const generate = vi.fn().mockReturnValue(ok({ count: 4 }));
    render(<GenerateCards identityRevision={7} label="Conjure cards" generate={generate} />);
    await userEvent.click(screen.getByRole("button", { name: "Conjure cards" }));
    expect(generate).toHaveBeenCalledWith(7);
    expect(await screen.findByRole("status")).toHaveTextContent("4 cards made.");
    expect(nav.refresh).toHaveBeenCalled();
  });

  it("says so when there is nothing new, and refuses silently stale input honestly", async () => {
    const generate = vi
      .fn()
      .mockReturnValueOnce(ok({ count: 0 }))
      .mockReturnValueOnce(
        Promise.resolve({ ok: false, code: "stale", message: "Your identity changed." } as const),
      );
    render(<GenerateCards identityRevision={7} label="Conjure cards" generate={generate} />);
    await userEvent.click(screen.getByRole("button"));
    expect(await screen.findByRole("status")).toHaveTextContent("Nothing new");
    await userEvent.click(screen.getByRole("button"));
    expect(await screen.findByRole("alert")).toHaveTextContent("Your identity changed.");
  });

  it("sends the user to sign in when the session ended", async () => {
    const generate = vi
      .fn()
      .mockResolvedValue({ ok: false, code: "unauthenticated", message: "x" });
    render(<GenerateCards identityRevision={1} label="Go" generate={generate} />);
    await userEvent.click(screen.getByRole("button"));
    await waitFor(() => expect(nav.replace).toHaveBeenCalledWith("/sign-in?next=/app/studio"));
  });
});

describe("CardControls", () => {
  const setup = (card = cardFixture()) => {
    const edit = vi.fn().mockReturnValue(ok());
    const regenerate = vi.fn().mockReturnValue(ok({ status: "created", dropped: 0 }));
    const remove = vi.fn().mockReturnValue(ok());
    render(
      <CardControls
        card={card}
        identityRevision={5}
        edit={edit}
        regenerate={regenerate}
        remove={remove}
      />,
    );
    return { edit, regenerate, remove };
  };

  it("sends only what changed, with the version it was shown", async () => {
    const { edit } = setup();
    const title = screen.getByLabelText("Title");
    await userEvent.clear(title);
    await userEvent.type(title, "My name");
    await userEvent.selectOptions(screen.getByLabelText("Palette"), "bone");
    await userEvent.click(screen.getByRole("checkbox", { name: "Maps" }));
    await userEvent.click(screen.getByRole("button", { name: "Save my changes" }));
    expect(edit).toHaveBeenCalledWith(cardFixture().id, {
      expected_version: 1,
      title: "My name",
      art: { palette: "bone" },
      claim_ids: ["11111111-1111-4111-8111-111111111111"],
    });
    expect(await screen.findByRole("status")).toHaveTextContent("new revision");
  });

  it("does not call the API when nothing changed, and keeps at least one claim", async () => {
    const { edit } = setup();
    await userEvent.click(screen.getByRole("button", { name: "Save my changes" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Nothing has changed");
    await userEvent.click(screen.getByRole("checkbox", { name: "Folklore" }));
    await userEvent.click(screen.getByRole("checkbox", { name: "Maps" }));
    await userEvent.click(screen.getByRole("button", { name: "Save my changes" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("at least one claim");
    expect(edit).not.toHaveBeenCalled();
  });

  it("regenerates against the identity revision shown and asks before replacing the user's words", async () => {
    const mine = cardFixture();
    mine.content.title_source = "user";
    const { regenerate } = setup(mine);
    await userEvent.click(screen.getByRole("button", { name: "Regenerate this card" }));
    expect(regenerate).toHaveBeenLastCalledWith(mine.id, {
      expected_version: 1,
      expected_identity_revision: 5,
      replace_my_text: false,
    });
    await userEvent.click(screen.getByRole("checkbox", { name: /Replace the words I wrote/ }));
    await userEvent.click(screen.getByRole("button", { name: "Regenerate this card" }));
    expect(regenerate).toHaveBeenLastCalledWith(
      mine.id,
      expect.objectContaining({ replace_my_text: true }),
    );
  });

  it("hides the replace option when the user wrote nothing", () => {
    setup();
    expect(screen.queryByRole("checkbox", { name: /Replace the words/ })).toBeNull();
  });

  it("explains a stale card instead of overwriting it", async () => {
    const edit = vi.fn().mockResolvedValue({
      ok: false,
      code: "stale",
      message: "This card changed somewhere else.",
    });
    render(
      <CardControls
        card={cardFixture()}
        identityRevision={5}
        edit={edit}
        regenerate={vi.fn()}
        remove={vi.fn()}
      />,
    );
    fireEvent.change(screen.getByLabelText("Title"), { target: { value: "Other" } });
    await userEvent.click(screen.getByRole("button", { name: "Save my changes" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("changed somewhere else");
    expect(nav.refresh).toHaveBeenCalled();
  });

  it("asks before deleting and goes back to the gallery afterwards", async () => {
    const { remove } = setup();
    await userEvent.click(screen.getByRole("button", { name: "Delete this card" }));
    expect(remove).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "Keep it" }));
    await userEvent.click(screen.getByRole("button", { name: "Delete this card" }));
    await userEvent.click(screen.getByRole("button", { name: "Yes, delete this card" }));
    expect(remove).toHaveBeenCalledWith(cardFixture().id);
    await waitFor(() => expect(nav.replace).toHaveBeenCalledWith("/app/studio"));
  });

  it("labels every control and is reachable in a sensible order by keyboard", async () => {
    setup();
    const form = screen.getByRole("form", { name: "Edit this card" });
    const controls = form.querySelectorAll("input, select, textarea, button");
    for (const el of Array.from(controls)) {
      const named =
        el.getAttribute("aria-label") ||
        (el.id && document.querySelector(`label[for="${el.id}"]`)) ||
        el.closest("label") ||
        el.textContent;
      expect(named, el.outerHTML).toBeTruthy();
    }
    await userEvent.tab();
    expect(screen.getByLabelText("Title")).toHaveFocus();
  });
});
