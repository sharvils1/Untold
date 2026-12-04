import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { publicFixture } from "@/components/public/fixtures";
import { DEMO_HANDLES } from "@/lib/demo";
import { FIXTURE_PEOPLE } from "@/lib/judge/demo-fixture";
import { DEMO_MARKER } from "@/lib/judge/demo-world";

type Mode = "empty" | "down" | "squatter" | "api";
const state = vi.hoisted(() => ({ mode: "empty" as Mode }));

vi.mock("next/navigation", () => ({
  notFound: () => {
    throw new Error("NEXT_NOT_FOUND");
  },
  redirect: (to: string) => {
    throw new Error(`NEXT_REDIRECT ${to}`);
  },
}));
vi.mock("@/lib/api/public", () => ({
  getPublicProfile: async (handle: string) => {
    if (state.mode === "down") return { status: "unavailable" };
    if (state.mode === "squatter")
      return {
        status: "ok",
        profile: publicFixture({
          handle,
          display_name: "Real Person",
          introduction: "I am a real person who happened to pick this handle.",
          attributes: [{ id: "x", category: "custom", label: "Real secret", value: "Real data." }],
        }),
      };
    if (state.mode === "api")
      return {
        status: "ok",
        profile: publicFixture({
          handle,
          display_name: "From The Api",
          introduction: `${DEMO_MARKER} Served by the API.`,
          has_avatar: false,
        }),
      };
    return { status: "not_found" };
  },
}));

import DiscoverPage from "./discover/page";
import PersonPage from "./people/[handle]/page";

const q = (path?: string) => Promise.resolve({ path });
const person = (handle: string) =>
  PersonPage({ params: Promise.resolve({ handle }), searchParams: q(undefined) });

beforeEach(() => {
  state.mode = "empty";
});
afterEach(cleanup);

// --- private data in tools/demo/people.py: statements marked public=False ---------------------
const peopleSource = readFileSync(
  resolve(__dirname, "../../../../../../tools/demo/people.py"),
  "utf8",
);
const PRIVATE = [
  ...peopleSource.matchAll(/\(\s*"[a-z_]+",\s*"([^"]+)",\s*"([^"]+)",\s*False,?\s*\)/g),
].map((m) => ({ label: m[1]!, value: m[2]! }));

describe("the static fictional community", () => {
  it("covers only allowlisted demo handles, each with the demo marker", () => {
    expect(FIXTURE_PEOPLE.length).toBeGreaterThanOrEqual(6);
    for (const { handle, profile } of FIXTURE_PEOPLE) {
      expect(DEMO_HANDLES).toContain(handle);
      expect(profile.handle).toBe(handle);
      expect(profile.introduction?.startsWith(DEMO_MARKER)).toBe(true);
    }
  });

  it("copies only public statements that exist in tools/demo/people.py", () => {
    expect(PRIVATE.length).toBeGreaterThan(5); // the regex really found the private statements
    for (const { profile } of FIXTURE_PEOPLE)
      for (const a of profile.attributes) expect(peopleSource).toContain(a.value);
  });

  it("contains no private statement, evidence, email or contact field", () => {
    const json = JSON.stringify(FIXTURE_PEOPLE);
    for (const { label, value } of PRIVATE) {
      expect(json).not.toContain(value);
      expect(json).not.toContain(label);
    }
    expect(json).not.toMatch(/@demo\.untold\.example|"email"|"evidence"|"visibility"|"user_id"/);
    for (const { profile } of FIXTURE_PEOPLE) {
      expect(Object.keys(profile).sort()).toEqual(
        [
          "attributes",
          "cards",
          "display_name",
          "handle",
          "has_avatar",
          "interests",
          "introduction",
        ].sort(),
      );
    }
  });
});

describe.each<Mode>(["empty", "down", "squatter"])("anonymous judge, API mode: %s", (mode) => {
  beforeEach(() => {
    state.mode = mode;
  });

  it("discovers several labelled fictional people without signing in", async () => {
    const { container } = render(await DiscoverPage({ searchParams: q(undefined) }));
    expect(screen.getByTestId("fixture-notice")).toHaveTextContent(/not fetched from the API/);
    const links = [...container.querySelectorAll('a[href^="/judges/demo/people/"]')];
    const handles = new Set(
      links.map((a) => a.getAttribute("href")!.split("?")[0]!.split("/").pop()),
    );
    expect(handles.size).toBe(FIXTURE_PEOPLE.length);
    expect(screen.getAllByText("Demo profile")).toHaveLength(FIXTURE_PEOPLE.length);
    expect(container.querySelector('a[href^="/app"]')).toBeNull();
  });

  it("never shows private statements or a real user, on discovery or on any profile", async () => {
    const pages = [await DiscoverPage({ searchParams: q(undefined) })];
    for (const { handle } of FIXTURE_PEOPLE) pages.push(await person(handle));
    for (const page of pages) {
      const { container, unmount } = render(page);
      const text = container.textContent ?? "";
      for (const { label, value } of PRIVATE) {
        expect(text).not.toContain(value);
        expect(text).not.toContain(label);
      }
      expect(text).not.toMatch(/Real Person|Real secret|Real data|real person who happened/);
      expect(text).not.toMatch(/@demo\.untold\.example|source evidence:/i);
      unmount();
    }
  });

  it("opens every discovered profile read-only, labelled, and honest about its source", async () => {
    for (const { handle, profile } of FIXTURE_PEOPLE) {
      const { container, unmount } = render(await person(handle));
      expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(profile.display_name!);
      expect(screen.getByText("Demo profile")).toBeInTheDocument();
      expect(screen.getByTestId("fixture-notice")).toBeInTheDocument();
      expect(container.textContent).toMatch(/not fetched from the live API/);
      expect(container.textContent).not.toMatch(/public API sent exactly/);
      expect(container.querySelectorAll("form, button, input, select, textarea")).toHaveLength(0);
      expect(container.querySelector('a[href="/sign-up"]')).toBeNull();
      unmount();
    }
  });

  it("does not list Circles it cannot link to", async () => {
    render(await DiscoverPage({ searchParams: q(undefined) }));
    expect(screen.queryByRole("region", { name: /Circles in the demo world/ })).toBeNull();
  });

  it("still 404s a handle outside the allowlist", async () => {
    await expect(person("ghostwriter")).rejects.toThrow("NEXT_NOT_FOUND");
  });

  it("shows a demo person outside the fixture as absent, not invented", async () => {
    render(await person("mira_vale"));
    expect(screen.getByRole("status")).toBeInTheDocument();
    expect(screen.queryByText("Mira Vale")).toBeNull();
  });
});

describe("when the public API has the people", () => {
  it("uses the API and shows no fixture notice or fixture names", async () => {
    state.mode = "api";
    const { container } = render(await DiscoverPage({ searchParams: q(undefined) }));
    expect(screen.queryByTestId("fixture-notice")).toBeNull();
    expect(container.textContent).toContain("From The Api");
    expect(container.textContent).not.toContain("Bundled sample");
    expect(container.textContent).not.toContain("Lighthouses"); // a bundled Thea statement
    cleanup();
    render(await person("thea_marlowe"));
    expect(screen.queryByTestId("fixture-notice")).toBeNull();
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("From The Api");
  });
});
