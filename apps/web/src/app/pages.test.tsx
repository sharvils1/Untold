import { cleanup, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

vi.mock("next/font/local", () => ({ default: () => ({ variable: "" }) }));
vi.mock("next/navigation", () => ({
  usePathname: () => "/",
  useRouter: () => ({ replace: vi.fn(), refresh: vi.fn() }),
}));
const signedIn = vi.hoisted(() => ({ value: false }));
vi.mock("@/lib/auth/session", () => ({ isSignedIn: async () => signedIn.value }));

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
  it("never skips a heading level and nests the card empty state under its section", async () => {
    render(await HomePage());
    expectNoSkippedLevels(headingLevels());
    expect(screen.getByRole("heading", { name: "No card yet", level: 3 })).toBeInTheDocument();
  });

  it("has exactly one h1 and the journey as an ordered list of every step", async () => {
    render(await HomePage());
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    const items = within(screen.getByRole("region", { name: /seven steps/i })).getAllByRole(
      "listitem",
    );
    expect(items).toHaveLength(journey.steps.length);
  });

  it("leads visitors to sign-in, and signed-in users back to their reflection", async () => {
    render(await HomePage());
    expect(screen.getByRole("link", { name: "Enter the mirror" })).toHaveAttribute(
      "href",
      "/sign-in",
    );
    expect(screen.getByRole("link", { name: /see how the mirror works/i })).toHaveAttribute(
      "href",
      "#journey",
    );
    expect(document.getElementById("journey")).not.toBeNull();
    cleanup();
    signedIn.value = true;
    render(await HomePage());
    expect(screen.getByRole("link", { name: "Return to your reflection" })).toHaveAttribute(
      "href",
      "/app",
    );
    expect(screen.queryByRole("link", { name: "Enter the mirror" })).toBeNull();
    signedIn.value = false;
  });

  it("shows an honest empty state instead of a fabricated identity card", async () => {
    render(await HomePage());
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
  it("is not linked from the public navigation or footer", async () => {
    const home = await HomePage();
    render(<SiteShell>{home}</SiteShell>);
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
