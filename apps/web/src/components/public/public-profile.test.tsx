import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { PublicProfileView } from "./PublicProfileView";
import { publicFixture } from "./fixtures";

describe("PublicProfileView", () => {
  it("shows the person in their own words with a proper outline", () => {
    render(<PublicProfileView profile={publicFixture()} avatarSrc="/u/ghostwriter/avatar" />);
    expect(screen.getByRole("heading", { level: 1, name: "Ghost Writer" })).toBeInTheDocument();
    expect(screen.getByText(/I write at night/)).toBeInTheDocument();
    expect(screen.getByText("@ghostwriter")).toBeInTheDocument();
    expect(screen.getByRole("img", { name: /Portrait chosen by Ghost Writer/ })).toHaveAttribute(
      "src",
      "/u/ghostwriter/avatar",
    );
    const interests = screen.getByRole("list", { name: "Interests" });
    expect(within(interests).getAllByRole("listitem")).toHaveLength(2);
    expect(screen.getByRole("heading", { level: 2, name: /what they say/i })).toBeInTheDocument();
    expect(screen.getByText("Night walks")).toBeInTheDocument();
    expect(screen.getByText(/On the mirror since October 2026/)).toBeInTheDocument();
  });

  it("draws cards as labelled images that are not called private", () => {
    const { container } = render(<PublicProfileView profile={publicFixture()} />);
    const svg = container.querySelector("svg[role='img']");
    expect(svg).not.toBeNull();
    expect(svg?.querySelector("desc")?.textContent).toMatch(/^Identity card\./);
    expect(container.innerHTML).not.toContain("Private identity card");
  });

  it("falls back to the handle and a monogram, and omits empty sections", () => {
    render(
      <PublicProfileView
        profile={publicFixture({
          display_name: null,
          introduction: null,
          interests: [],
          attributes: [],
          cards: [],
          has_avatar: false,
        })}
      />,
    );
    expect(screen.getByRole("heading", { level: 1, name: "@ghostwriter" })).toBeInTheDocument();
    expect(screen.queryByRole("img")).toBeNull();
    expect(screen.queryByRole("list", { name: "Interests" })).toBeNull();
    expect(screen.queryByText(/what they say/i)).toBeNull();
    expect(screen.queryByText("Expression cards")).toBeNull();
  });

  it("renders no private controls for a visitor", () => {
    render(<PublicProfileView profile={publicFixture()} />);
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(screen.queryByRole("checkbox")).toBeNull();
    const links = screen.getAllByRole("link").map((l) => l.getAttribute("href"));
    expect(links).toEqual(["/sign-up"]);
  });

  it("escapes hostile text instead of injecting it", () => {
    const { container } = render(
      <PublicProfileView
        profile={publicFixture({
          introduction: "<img src=x onerror=alert(1)>",
          attributes: [
            { id: "x", category: "custom", label: "<b>bold</b>", value: "<script>1</script>" },
          ],
          cards: [],
        })}
      />,
    );
    expect(container.querySelector("script")).toBeNull();
    expect(container.querySelector("b")).toBeNull();
    expect(screen.getByText(/onerror/)).toBeInTheDocument();
  });

  it("hides the sign-up call in a preview", () => {
    render(<PublicProfileView profile={publicFixture()} preview />);
    expect(screen.queryAllByRole("link")).toHaveLength(0);
  });
});

describe("PublicProfileView inside a page (preview)", () => {
  it("keeps the page outline: no second h1, levels only go down", () => {
    render(<PublicProfileView profile={publicFixture()} preview />);
    expect(screen.queryByRole("heading", { level: 1 })).toBeNull();
    expect(screen.getByRole("heading", { level: 3, name: "Ghost Writer" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 4, name: /what they say/i })).toBeInTheDocument();
  });
});
