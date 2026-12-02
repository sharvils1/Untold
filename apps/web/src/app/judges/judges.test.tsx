import { existsSync } from "node:fs";
import { resolve } from "node:path";
import { render, screen, within } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

const signedIn = vi.hoisted(() => ({ value: false }));
vi.mock("@/lib/auth/session", () => ({ isSignedIn: async () => signedIn.value }));
vi.mock("next/navigation", () => ({
  notFound: () => {
    throw new Error("NEXT_NOT_FOUND");
  },
}));

import { JUDGE_HANDLE, judgePaths } from "@/copy/judges";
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

  it("leads visitors to sign-in and signed-in users to the app", async () => {
    signedIn.value = false;
    const { unmount } = render(await JudgesPage());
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
      expect(
        screen.getAllByRole("link", { name: new RegExp(`^${p.steps[0]!.cta}`) }).length,
      ).toBeGreaterThan(0);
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

  it("points public steps at demo people or the home page", () => {
    for (const p of judgePaths)
      for (const s of p.steps)
        if (s.kind === "public" && s.href.startsWith("/u/")) {
          expect(DEMO_HANDLES).toContain(s.href.slice(3));
        }
    expect(DEMO_HANDLES).toContain(JUDGE_HANDLE);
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
