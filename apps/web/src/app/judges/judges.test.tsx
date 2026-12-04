import { existsSync } from "node:fs";
import { resolve } from "node:path";
import { fireEvent, render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

const signedIn = vi.hoisted(() => ({ value: false }));
vi.mock("@/lib/auth/session", () => ({ isSignedIn: async () => signedIn.value }));
vi.mock("next/navigation", () => ({
  notFound: () => {
    throw new Error("NEXT_NOT_FOUND");
  },
}));

import { DEMO_ROUTES, JUDGE_HANDLE, judgePaths, stepHref } from "@/copy/judges";
import { DEMO_HANDLES } from "@/lib/demo";
import JudgesPage from "./page";
import JudgePathPage, { generateStaticParams } from "./[slug]/page";

const ROOT = resolve(__dirname, "../../../../..");

function levels(): number[] {
  return [...document.querySelectorAll("h1, h2, h3, h4")].map((h) => Number(h.tagName[1]));
}

describe("judge landing", () => {
  it("offers all six paths, one h1 and no skipped heading levels", async () => {
    render(await JudgesPage());
    expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
    const list = within(screen.getByRole("region", { name: /choose how to walk through/i }));
    expect(list.getAllByRole("listitem")).toHaveLength(6);
    levels().forEach((l, i, all) => {
      if (i > 0) expect(l - all[i - 1]!).toBeLessThanOrEqual(1);
    });
  });

  it("says no account is needed and offers the full product only as an explicit choice", async () => {
    signedIn.value = false;
    const { unmount } = render(await JudgesPage());
    expect(screen.getByText(/No account is needed/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Enter the full product" })).toHaveAttribute(
      "href",
      "/sign-in",
    );
    unmount();
    signedIn.value = true;
    render(await JudgesPage());
    expect(screen.getByRole("link", { name: "Return to the product" })).toHaveAttribute(
      "href",
      "/app",
    );
    signedIn.value = false;
  });

  it("links every path to its page", async () => {
    render(await JudgesPage());
    for (const p of judgePaths) {
      expect(screen.getByRole("link", { name: new RegExp(p.name) })).toHaveAttribute(
        "href",
        `/judges/${p.slug}`,
      );
    }
  });
});

describe("judge landing: costume showcase", () => {
  it("offers the showcase before the paths, links into the demo, and labels the artwork", async () => {
    render(await JudgesPage());
    const region = within(
      screen.getByRole("region", { name: "Meet six costumes from the mirror" }),
    );
    expect(region.getByRole("link", { name: "Open the Costume Showcase" })).toHaveAttribute(
      "href",
      "/judges/demo/discover#costume-showcase",
    );
    expect(region.getAllByRole("listitem")).toHaveLength(6);
    // Also reachable from the hero, above the fold.
    expect(
      screen.getByRole("link", { name: "Or meet the six Halloween costumes" }),
    ).toHaveAttribute("href", "/judges/demo/discover#costume-showcase");
    expect(region.getByText(/Pre-generated Halloween demo artwork/)).toBeInTheDocument();
    expect(region.getByText(/not the judges/)).toBeInTheDocument();
    const teaser = screen.getByRole("region", { name: "Meet six costumes from the mirror" });
    const paths = screen.getByRole("region", { name: /Choose how to walk through/ });
    expect(teaser.compareDocumentPosition(paths) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });
  it("falls back to a monogram for a missing portrait", async () => {
    render(await JudgesPage());
    const region = within(
      screen.getByRole("region", { name: "Meet six costumes from the mirror" }),
    );
    for (const img of region.getAllByRole("img")) fireEvent.error(img);
    expect(region.getAllByRole("img", { name: "No portrait available" })).toHaveLength(6);
  });
});

describe("judge paths", () => {
  it("has six statically generated slugs", () => {
    expect(generateStaticParams().map((p) => p.slug)).toEqual(judgePaths.map((p) => p.slug));
    expect(judgePaths).toHaveLength(6);
  });

  it("renders every path with an h1 and every step", async () => {
    for (const p of judgePaths) {
      const { unmount } = render(
        await JudgePathPage({ params: Promise.resolve({ slug: p.slug }) }),
      );
      expect(screen.getAllByRole("heading", { level: 1 })).toHaveLength(1);
      expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(p.name);
      for (const step of p.steps) {
        expect(screen.getAllByRole("link", { name: new RegExp(`^${step.cta}`) }).length).toBe(1);
      }
      levels().forEach((l, i, all) => {
        if (i > 0) expect(l - all[i - 1]!).toBeLessThanOrEqual(1);
      });
      unmount();
    }
  });

  it("is a 404 for an unknown slug", async () => {
    await expect(JudgePathPage({ params: Promise.resolve({ slug: "nope" }) })).rejects.toThrow(
      "NEXT_NOT_FOUND",
    );
  });

  it("points repository steps only at files that exist", () => {
    for (const p of judgePaths)
      for (const s of p.steps)
        if (s.kind === "repo") {
          expect(existsSync(resolve(ROOT, s.href)), `${p.slug}: ${s.href}`).toBe(true);
        }
  });

  it("keeps every step inside the public demo or the repository, never a signed-in screen", () => {
    for (const p of judgePaths)
      for (const s of p.steps) {
        expect(["demo", "repo"], `${p.slug}: ${s.title}`).toContain(s.kind);
        const href = stepHref(s, p.slug);
        if (s.kind === "demo") {
          expect(href.startsWith("/judges/demo/"), href).toBe(true);
          expect(href).toContain(`?path=${p.slug}`);
          const route = s.href.split("#")[0]!;
          expect(DEMO_ROUTES as readonly string[], `${p.slug}: ${route}`).toContain(route);
          expect(href).not.toMatch(/\/app(\/|$)|sign-in|sign-up/);
        } else {
          expect(href.startsWith("https://github.com/sharvils1/Untold/")).toBe(true);
        }
      }
  });

  it("sends person routes only to fictional demo people", () => {
    for (const p of judgePaths)
      for (const s of p.steps)
        if (s.kind === "demo" && s.href.startsWith("people/")) {
          expect(DEMO_HANDLES).toContain(s.href.slice(7).split("#")[0]);
        }
    expect(DEMO_HANDLES).toContain(JUDGE_HANDLE);
  });

  it("gives every path a different journey, not the same list of screens", () => {
    const journeys = judgePaths.map((p) =>
      p.steps
        .filter((s) => s.kind === "demo")
        .map((s) => s.href)
        .join("|"),
    );
    expect(new Set(journeys).size).toBe(journeys.length);
  });

  it("says the demo needs no sign-in on every path", async () => {
    for (const p of judgePaths) {
      const { unmount } = render(
        await JudgePathPage({ params: Promise.resolve({ slug: p.slug }) }),
      );
      expect(screen.getByText(/No account needed/)).toBeInTheDocument();
      expect(screen.queryByText(/Needs sign-in/)).toBeNull();
      unmount();
    }
  });

  it("states the Kiro record honestly: hooks and agents are only configured", () => {
    const kiro = judgePaths.find((p) => p.slug === "behind-the-mirror")!;
    const status = (name: string) => kiro.capabilities!.find((c) => c.name === name)!.status;
    expect(status("Hooks")).toBe("Configured");
    expect(status("Custom agents")).toBe("Configured");
    expect(status("Kiro Powers")).toBe("Not used");
  });

  it("names no real person", () => {
    const text = JSON.stringify(judgePaths).toLowerCase();
    expect(text).not.toMatch(/judge [A-Z][a-z]+ [A-Z]/);
  });
});
