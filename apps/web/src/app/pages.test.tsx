import { render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("next/navigation", () => ({ usePathname: () => "/" }));
vi.mock("next/font/local", () => ({ default: () => ({ variable: "" }) }));

import { journey } from "@/copy/haunted";
import { SiteShell } from "@/components/SiteShell";
import DesignPage, { metadata as designMetadata } from "./design/page";
import NotFound from "./not-found";
import HomePage from "./page";

function headingLevels(): number[] {
  return [...document.querySelectorAll("h1, h2, h3, h4, h5, h6")].map((h) => Number(h.tagName[1]));
}

function expectNoSkippedLevels(levels: number[]) {
  levels.forEach((level, i) => {
    if (i > 0) expect(level - levels[i - 1]!).toBeLessThanOrEqual(1);
  });
}

describe("landing page", () => {
  it("never skips a heading level and nests the card empty state under its section", () => {
    render(<HomePage />);
    expectNoSkippedLevels(headingLevels());
    expect(screen.getByRole("heading", { name: "No card yet", level: 3 })).toBeInTheDocument();
  });

  it("has exactly one h1 and the journey as an ordered list of every step", () => {
    render(<HomePage />);
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    const items = within(screen.getByRole("region", { name: /seven steps/i })).getAllByRole(
      "listitem",
    );
    expect(items).toHaveLength(journey.steps.length);
  });

  it("only offers a call to action that works (in-page anchor, no unbuilt routes)", () => {
    render(<HomePage />);
    const cta = screen.getByRole("link", { name: /see how the mirror works/i });
    expect(cta).toHaveAttribute("href", "#journey");
    expect(document.getElementById("journey")).not.toBeNull();
    for (const link of screen.getAllByRole("link")) {
      expect(link.getAttribute("href")).not.toMatch(/sign-in|sign-up|\/app/);
    }
  });

  it("shows an honest empty state instead of a fabricated identity card", () => {
    render(<HomePage />);
    const card = screen.getByRole("article", { name: /identity card placeholder/i });
    expect(within(card).getByText("No card yet")).toBeInTheDocument();
  });
});

describe("site shell", () => {
  it("renders navigation with the current page marked and a skip link", () => {
    render(
      <SiteShell>
        <p>content</p>
      </SiteShell>,
    );
    expect(screen.getByRole("link", { name: "Skip to content" })).toBeInTheDocument();
    const nav = screen.getByRole("navigation", { name: "Primary" });
    const current = within(nav).getAllByRole("link", { name: "The mirror", hidden: true });
    expect(current.some((l) => l.getAttribute("aria-current") === "page")).toBe(true);
  });
});

describe("design reference and not-found", () => {
  it("is not linked from the public navigation or footer", () => {
    render(
      <SiteShell>
        <HomePage />
      </SiteShell>,
    );
    for (const link of screen.getAllByRole("link", { hidden: true })) {
      expect(link.getAttribute("href")).not.toMatch(/design/);
    }
  });

  it("keeps its noindex setting", () => {
    expect(designMetadata.robots).toEqual({ index: false });
  });

  it("renders loading, error and empty examples", () => {
    render(<DesignPage />);
    expect(screen.getByRole("status")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Nothing here yet" })).toBeInTheDocument();
  });

  it("never skips a heading level", () => {
    render(<DesignPage />);
    expectNoSkippedLevels(headingLevels());
  });

  it("not-found links back home", () => {
    render(<NotFound />);
    expect(screen.getByRole("link", { name: "Back to the mirror" })).toHaveAttribute("href", "/");
  });
});
