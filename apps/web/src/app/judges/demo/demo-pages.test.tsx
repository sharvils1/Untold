import { fireEvent, render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { publicFixture } from "@/components/public/fixtures";
import type { PublicProfileBody } from "@/lib/api/types";
import { PortraitImage } from "@/components/judge-demo/PortraitImage";
import { normalizePath } from "@/copy/judge-demo";
import { judgePaths } from "@/copy/judges";
import { DEMO_HANDLES } from "@/lib/demo";

type Mode = "seeded" | "unseeded" | "squatter" | "down";
const state = vi.hoisted(() => ({ mode: "seeded" as Mode, calls: [] as string[] }));
const AVATAR_HANDLES = ["mirror_guest", "thea_marlowe", "sable_ito"];

vi.mock("next/navigation", () => ({
  notFound: () => {
    throw new Error("NEXT_NOT_FOUND");
  },
  redirect: (to: string) => {
    throw new Error(`NEXT_REDIRECT ${to}`);
  },
}));

function profileFor(handle: string): PublicProfileBody {
  return publicFixture({
    handle,
    display_name: handle
      .split("_")
      .map((w) => w[0]!.toUpperCase() + w.slice(1))
      .join(" "),
    introduction: `Demo account. A fictional person written for the UNTOLD demo. About ${handle}.`,
    has_avatar: AVATAR_HANDLES.includes(handle),
    attributes: [
      {
        id: `${handle}-1`,
        category: "interest",
        label: "Folklore",
        value: `Public line of ${handle}.`,
      },
      { id: `${handle}-2`, category: "interest", label: "Hand-drawn maps", value: "Draws maps." },
    ],
  });
}

vi.mock("@/lib/api/public", () => ({
  getPublicProfile: async (handle: string) => {
    state.calls.push(handle);
    if (state.mode === "down") return { status: "unavailable" };
    if (state.mode === "unseeded") return { status: "not_found" };
    if (state.mode === "squatter")
      return {
        status: "ok",
        profile: publicFixture({
          handle,
          display_name: "Real Person",
          introduction: "I am a real person who happened to pick this handle.",
          interests: [{ id: "music", label: "Music" }],
          attributes: [{ id: "x", category: "custom", label: "Real secret", value: "Real data." }],
        }),
      };
    return { status: "ok", profile: profileFor(handle) };
  },
}));

import AvatarsPage from "./avatars/page";
import CardsPage from "./cards/page";
import DemoIndex from "./page";
import DiscoverPage from "./discover/page";
import PersonPage from "./people/[handle]/page";
import ReconcilePage from "./reconcile/page";

const q = (path?: string | string[]) => Promise.resolve({ path });
const hrefs = () =>
  [...document.querySelectorAll("a[href]")].map((a) => a.getAttribute("href") as string);

/** Links may go: into the demo, back to the guide or to the path you came from, or out through
 * the one explicit way into the full product. Nothing else. */
function expectOnlyDemoNavigation(slug?: string | null) {
  for (const a of document.querySelectorAll("a[href]")) {
    const href = a.getAttribute("href")!;
    const ok =
      href.startsWith("/judges/demo/") ||
      href === "/judges" ||
      href === "/judges#paths" ||
      (slug ? href === `/judges/${slug}` : /^\/judges\/[a-z-]+$/.test(href)) ||
      href.startsWith("#") ||
      (href === "/sign-in" && a.hasAttribute("data-full-product"));
    expect(ok, `unexpected link ${href}`).toBe(true);
    expect(href).not.toMatch(/^\/app(\/|$)/);
  }
}

function expectReadOnly() {
  expect(document.querySelectorAll("form, button, input, select, textarea")).toHaveLength(0);
}

function expectHeadingOrder() {
  const levels = [...document.querySelectorAll("h1, h2, h3, h4")].map((h) => Number(h.tagName[1]));
  expect(levels.filter((l) => l === 1)).toHaveLength(1);
  levels.forEach((l, i) => {
    if (i > 0) expect(l - levels[i - 1]!).toBeLessThanOrEqual(1);
  });
}

beforeEach(() => {
  state.mode = "seeded";
  state.calls = [];
});

describe("curated discoveries", () => {
  it("lists the fictional people with reasons, all labelled, with no way to act", async () => {
    render(await DiscoverPage({ searchParams: q("find-your-people") }));
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(
      "Found through who they are",
    );
    expect(screen.getAllByText("Demo profile").length).toBe(DEMO_HANDLES.length);
    expect(screen.getAllByText(/both: Folklore \(interest\)/).length).toBeGreaterThan(0);
    expect(screen.getByRole("note")).toHaveTextContent(/fictional demo world/i);
    expectOnlyDemoNavigation();
    expectReadOnly();
    expectHeadingOrder();
  });

  it("changes emphasis with the path the judge came from", async () => {
    const a = render(await DiscoverPage({ searchParams: q("impossible-idea") }));
    const first = screen.getByRole("heading", { level: 1 }).textContent;
    a.unmount();
    render(await DiscoverPage({ searchParams: q("haunted-experience") }));
    expect(screen.getByRole("heading", { level: 1 }).textContent).not.toBe(first);
    expect(screen.getByRole("link", { name: /Back to The Haunted Experience/ })).toHaveAttribute(
      "href",
      "/judges/haunted-experience",
    );
  });

  it("carries the originating path in every link into the demo", async () => {
    render(await DiscoverPage({ searchParams: q("under-the-hood") }));
    const demo = hrefs().filter((h) => h.startsWith("/judges/demo/"));
    expect(demo.length).toBeGreaterThan(10);
    expect(demo.every((h) => h.includes("path=under-the-hood"))).toBe(true);
  });

  it("shows the Circles as seeded, public and private", async () => {
    render(await DiscoverPage({ searchParams: q(undefined) }));
    const circles = within(screen.getByRole("region", { name: /Circles in the demo world/ }));
    expect(circles.getByText("Lantern Readers")).toBeInTheDocument();
    expect(circles.getAllByText("Private Circle, by request")).toHaveLength(2);
  });

  it("falls back to the generic lens for an unknown path", async () => {
    render(await DiscoverPage({ searchParams: q("not-a-path") }));
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("The demo world, curated");
    expect(hrefs().some((h) => h.includes("not-a-path"))).toBe(false);
  });

  it("falls back to the labelled static community when nothing is seeded", async () => {
    state.mode = "unseeded";
    render(await DiscoverPage({ searchParams: q(undefined) }));
    expect(screen.getByTestId("fixture-notice")).toHaveTextContent(/not fetched from the API/);
    expect(screen.getAllByText("Demo profile").length).toBeGreaterThanOrEqual(6);
    expect(screen.queryByText("Lantern Readers")).toBeNull();
  });
  it("falls back to the labelled static community when the API cannot be reached", async () => {
    state.mode = "down";
    render(await DiscoverPage({ searchParams: q(undefined) }));
    expect(screen.getByTestId("fixture-notice")).toBeInTheDocument();
    expect(screen.queryByText(/clouded/)).toBeNull();
  });
  it("does not show the fixture notice when the API has the people", async () => {
    render(await DiscoverPage({ searchParams: q(undefined) }));
    expect(screen.queryByTestId("fixture-notice")).toBeNull();
  });
});
describe("only fictional people can appear", () => {
  it("requests only allowlisted handles", async () => {
    render(await DiscoverPage({ searchParams: q(undefined) }));
    expect(state.calls.length).toBeGreaterThan(0);
    expect(state.calls.every((h) => DEMO_HANDLES.includes(h))).toBe(true);
  });

  it("never shows a real person who claimed a demo handle", async () => {
    state.mode = "squatter";
    const { container } = render(await DiscoverPage({ searchParams: q(undefined) }));
    expect(container.textContent).not.toMatch(
      /Real Person|Real secret|Real data|who happened to pick/,
    );
    expect(screen.getByTestId("fixture-notice")).toBeInTheDocument();
  });

  it("answers a squatted person's page as absent, not as a fictional person", async () => {
    state.mode = "squatter";
    const { container } = render(
      await PersonPage({
        params: Promise.resolve({ handle: "mira_vale" }),
        searchParams: q(undefined),
      }),
    );
    expect(container.textContent).not.toMatch(/Real Person|Real secret/);
    expect(screen.getByRole("status")).toHaveTextContent(/not in the sample community/);
  });

  it("is a 404 for any handle that is not a demo person, and never fetches it", async () => {
    await expect(
      PersonPage({
        params: Promise.resolve({ handle: "ghostwriter" }),
        searchParams: q(undefined),
      }),
    ).rejects.toThrow("NEXT_NOT_FOUND");
    expect(state.calls).not.toContain("ghostwriter");
  });
});

describe("demo people", () => {
  it("shows the Demo profile label and no sign-up prompt", async () => {
    render(
      await PersonPage({
        params: Promise.resolve({ handle: "mirror_guest" }),
        searchParams: q("impossible-idea"),
      }),
    );
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Mirror Guest");
    expect(screen.getByText("Demo profile")).toBeInTheDocument();
    expect(document.querySelector('a[href="/sign-up"]')).toBeNull();
    expectOnlyDemoNavigation();
    expectReadOnly();
    expectHeadingOrder();
  });

  it("lists the fields the API sent and notes that private statements stay private", async () => {
    render(
      await PersonPage({
        params: Promise.resolve({ handle: "mirror_guest" }),
        searchParams: q("under-the-hood"),
      }),
    );
    const section = within(screen.getByRole("region", { name: /What this page is built from/ }));
    expect(
      section.getByText(/The public API sent exactly these fields, with no credentials/),
    ).toBeInTheDocument();
    expect(
      section.getByText(/Private statements, source evidence and contact details are not part/),
    ).toBeInTheDocument();
    expect(section.getByText(/were kept private/)).toBeInTheDocument();
  });
});

describe("reconciliation replay", () => {
  it("shows both synthetic sources, all four kinds and the decisions, without any API call", async () => {
    render(await ReconcilePage({ searchParams: q("impossible-idea") }));
    expect(state.calls).toEqual([]); // the replay needs no profile and no account
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(
      "The reconciliation, replayed",
    );
    expect(screen.getAllByText(/\(synthetic/).length).toBeGreaterThanOrEqual(2);
    for (const heading of [
      "Conflicts",
      "Described differently",
      "Agreement",
      "Mentioned by one source",
    ]) {
      expect(screen.getByRole("heading", { name: heading })).toBeInTheDocument();
    }
    expect(screen.getByText("Planner / Improviser")).toBeInTheDocument();
    expect(screen.getByText(/wrote their own version/)).toBeInTheDocument();
    expect(screen.getAllByText(/Synthetic demo evidence/).length).toBeGreaterThan(5);
    expect(screen.getByText(/Rejected by the guest/)).toBeInTheDocument();
    expect(screen.getByText(/deciding later/)).toBeInTheDocument();
    expect(screen.getByText(/owner-only and never public/)).toBeInTheDocument();
    expectOnlyDemoNavigation();
    expectReadOnly();
    expectHeadingOrder();
  });

  it("has the anchors the paths link to", async () => {
    const { container } = render(await ReconcilePage({ searchParams: q(undefined) }));
    for (const id of ["sources", "groups", "conflicts", "variations", "agreement", "unique"]) {
      expect(container.querySelector(`#${id}`), id).not.toBeNull();
    }
  });
});

describe("card showcase and avatar gallery", () => {
  it("shows cards from the demo people", async () => {
    render(await CardsPage({ searchParams: q(undefined) }));
    expect(screen.getAllByRole("figure").length).toBe(DEMO_HANDLES.length);
    expectOnlyDemoNavigation();
    expectReadOnly();
    expectHeadingOrder();
  });

  it("shows an image only for people with a published portrait, from the public avatar route", async () => {
    render(await AvatarsPage({ searchParams: q(undefined) }));
    const imgs = [...document.querySelectorAll("img")].filter(
      (i) => !i.getAttribute("src")!.startsWith("/demo/halloween/"),
    );
    expect(imgs.map((i) => i.getAttribute("src")).sort()).toEqual(
      AVATAR_HANDLES.map((h) => `/u/${h}/avatar`).sort(),
    );
    expect(screen.getByText(/nothing on these pages can make a new one/i)).toBeInTheDocument();
    expectOnlyDemoNavigation();
    expectReadOnly();
  });

  it("keeps honest placeholders when no portrait has been published", async () => {
    state.mode = "unseeded";
    render(await AvatarsPage({ searchParams: q(undefined) }));
    expect(document.querySelectorAll('img[src^="/u/"]')).toHaveLength(0);
    expect(screen.getByRole("status")).toBeInTheDocument();
  });

  it("is empty-state honest on the card page when nothing is seeded", async () => {
    state.mode = "unseeded";
    render(await CardsPage({ searchParams: q(undefined) }));
    expect(document.querySelectorAll("figure")).toHaveLength(0);
    expect(screen.getByRole("status")).toHaveTextContent(/not here yet/);
  });
});

describe("the demo front door", () => {
  it("redirects /judges/demo to the discoveries", () => {
    expect(() => DemoIndex()).toThrow("NEXT_REDIRECT /judges/demo/discover");
  });
});

describe("every path keeps its theme across the demo", () => {
  const person = (slug: string) =>
    PersonPage({
      params: Promise.resolve({ handle: "mirror_guest" }),
      searchParams: q(slug),
    });
  const pages: [string, (slug: string) => Promise<React.JSX.Element>][] = [
    ["discoveries", (s) => DiscoverPage({ searchParams: q(s) })],
    ["reconciliation", (s) => ReconcilePage({ searchParams: q(s) })],
    ["cards", (s) => CardsPage({ searchParams: q(s) })],
    ["avatars", (s) => AvatarsPage({ searchParams: q(s) })],
    ["a profile", person],
  ];

  for (const path of judgePaths) {
    it(`${path.slug}: every page names the path, links back to it and carries it on every demo link`, async () => {
      for (const [name, load] of pages) {
        const { unmount } = render(await load(path.slug));
        expect(screen.getByText(/Exploring:/), name).toHaveTextContent(path.name);
        expect(screen.getByRole("link", { name: `Back to ${path.name}` }), name).toHaveAttribute(
          "href",
          `/judges/${path.slug}`,
        );
        const demo = hrefs().filter((h) => h.startsWith("/judges/demo/"));
        expect(demo.length, name).toBeGreaterThan(3);
        for (const h of demo) expect(h, `${name}: ${h}`).toContain(`path=${path.slug}`);
        expectOnlyDemoNavigation(path.slug);
        unmount();
      }
    });
  }

  it("shows a plain default, not a blank, when the visitor did not come from a path", async () => {
    render(await DiscoverPage({ searchParams: q(undefined) }));
    expect(screen.getByText("Exploring: the whole demo world")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Choose a path" })).toHaveAttribute(
      "href",
      "/judges#paths",
    );
    expect(
      within(screen.getByRole("navigation", { name: "Judge demo" })).queryByRole("link", {
        name: /^Back to /,
      }),
    ).toBeNull();
    expect(hrefs().some((h) => h.includes("path="))).toBe(false);
  });
});

describe("source observations are kept apart from the public identity", () => {
  it("explains the two terms once, before the sources", async () => {
    render(await ReconcilePage({ searchParams: q(undefined) }));
    expect(screen.getByText("Source observation", { selector: "p" })).toBeInTheDocument();
    expect(screen.getByText("Public identity", { selector: "p" })).toBeInTheDocument();
    expect(screen.getByText(/shows no unpromoted observation/)).toBeInTheDocument();
  });

  it.each(["Asks before asserting", "Cabinet of found objects"])(
    "labels %s as a synthetic source observation that was not promoted to the public identity",
    async (label) => {
      render(await ReconcilePage({ searchParams: q(undefined) }));
      // In its group: the outcome says it was not promoted, and that it is sample content.
      const group = screen.getByRole("heading", { level: 4, name: label }).closest("li")!;
      const g = within(group);
      expect(g.getByText("Not promoted to the public identity")).toBeInTheDocument();
      expect(g.getByText(/synthetic source observation/)).toBeInTheDocument();
      expect(g.getByText(/not any real person/)).toBeInTheDocument();
      expect(g.queryByText("Promoted to the public identity")).toBeNull();
      // And in the source it came from.
      const source = screen
        .getAllByText(new RegExp(`^${label}:`))
        .find((el) => el.closest("section[aria-labelledby^='source-']"))!;
      const row = within(source.closest("li")!);
      expect(row.getByText("Source observation (synthetic)")).toBeInTheDocument();
      expect(row.getByText("Not promoted to the public identity")).toBeInTheDocument();
    },
  );

  it("says plainly when something was promoted", async () => {
    render(await ReconcilePage({ searchParams: q(undefined) }));
    const group = screen
      .getByRole("heading", { level: 4, name: "Walks after dark" })
      .closest("li")!;
    expect(within(group).getByText("Promoted to the public identity")).toBeInTheDocument();
    expect(within(group).queryByText(/Not promoted/)).toBeNull();
  });

  it("marks the rejected inference and the deferred statement as not promoted too", async () => {
    render(await ReconcilePage({ searchParams: q(undefined) }));
    const rejected = screen
      .getAllByText(/^Perfectionist:/)
      .find((el) => el.closest("section[aria-labelledby^='source-']"))!;
    expect(
      within(rejected.closest("li")!).getByText("Not promoted to the public identity"),
    ).toBeInTheDocument();
    const deferred = screen
      .getByRole("heading", { level: 4, name: "Slow, careful craft" })
      .closest("li")!;
    expect(within(deferred).getByText("Not promoted to the public identity")).toBeInTheDocument();
  });

  it("never presents these as a real person's private statements", async () => {
    const { container } = render(await ReconcilePage({ searchParams: q(undefined) }));
    expect(container.textContent).not.toMatch(/real user|your private|their private statement/i);
    expect(container.textContent).toMatch(/not any real person/);
  });
});

describe("portraits fall back honestly", () => {
  it("shows a labelled monogram, not a broken image, when a portrait cannot be loaded", () => {
    render(<PortraitImage src="/u/mira_vale/avatar" alt="Portrait" size={96} initial="M" />);
    const img = screen.getByRole("img", { name: "Portrait" });
    fireEvent.error(img);
    expect(screen.queryByRole("img", { name: "Portrait" })).toBeNull();
    const fallback = screen.getByRole("img", { name: "No portrait available" });
    expect(fallback).toHaveTextContent("M");
    expect(document.querySelector("img")).toBeNull();
  });

  it("makes no claim about how a portrait was made", async () => {
    render(await AvatarsPage({ searchParams: q(undefined) }));
    const text = document.body.textContent ?? "";
    expect(text).not.toMatch(/AI-generated|made by AI|generated by/i);
  });
});

/** Every visible label is whole: nothing blank, nothing half-made like "Exploring: ()". */
function expectNoBlankLabels(where: string) {
  const text = document.body.textContent ?? "";
  expect(text, where).not.toMatch(/Exploring:\s*(\(|$)/);
  expect(text, where).not.toMatch(/Back to\s*$/);
  expect(text, where).not.toMatch(/\(\s*\)/);
  expect(text, where).not.toMatch(/undefined|null|\[object/);
  for (const a of document.querySelectorAll("a[href]")) {
    expect(
      (a.textContent ?? "").trim().length,
      `${where}: empty link ${a.getAttribute("href")}`,
    ).toBeGreaterThan(0);
  }
}

describe("theme labels are exact", () => {
  const pages: [string, (p: string | string[] | undefined) => Promise<React.JSX.Element>][] = [
    ["discoveries", (p) => DiscoverPage({ searchParams: q(p) })],
    ["reconciliation", (p) => ReconcilePage({ searchParams: q(p) })],
    ["cards", (p) => CardsPage({ searchParams: q(p) })],
    ["avatars", (p) => AvatarsPage({ searchParams: q(p) })],
    [
      "a profile",
      (p) =>
        PersonPage({
          params: Promise.resolve({ handle: "mirror_guest" }),
          searchParams: q(p),
        }),
    ],
  ];

  for (const path of judgePaths) {
    it(`${path.slug}: "Exploring: ${path.name} (${path.lens})" and "Back to ${path.name}", word for word`, async () => {
      for (const [name, load] of pages) {
        const { unmount } = render(await load(path.slug));
        expect(screen.getByText(/Exploring:/).textContent, name).toBe(
          `Exploring: ${path.name} (${path.lens})`,
        );
        const back = screen.getByRole("link", { name: `Back to ${path.name}` });
        expect(back, name).toHaveAttribute("href", `/judges/${path.slug}`);
        expectNoBlankLabels(`${path.slug} / ${name}`);
        unmount();
      }
    });
  }

  const first = judgePaths[0]!;
  const second = judgePaths[2]!;
  const cases: [string, string | string[] | undefined, string | null][] = [
    ["missing", undefined, null],
    ["empty", "", null],
    ["spaces", "   ", null],
    ["unknown", "not-a-path", null],
    ["a path-like injection", "../../app/identity", null],
    ["a known slug with a suffix", `${first.slug}&x=1`, null],
    ["a slug in capitals", first.slug.toUpperCase(), first.slug],
    ["a slug with spaces around it", `  ${first.slug} `, first.slug],
    ["a repeated parameter, first one valid", [second.slug, "nope"], second.slug],
    ["a repeated parameter, first one unknown", ["nope", first.slug], null],
    ["an empty list", [], null],
  ];
  for (const [label, input, expected] of cases) {
    it(`handles ${label} gracefully`, async () => {
      expect(normalizePath(input)).toBe(expected);
      for (const [name, load] of pages) {
        const { unmount } = render(await load(input));
        const exploring = screen.getByText(/Exploring:/).textContent;
        if (expected) {
          const path = judgePaths.find((p) => p.slug === expected)!;
          expect(exploring, name).toBe(`Exploring: ${path.name} (${path.lens})`);
          expect(screen.getByRole("link", { name: `Back to ${path.name}` })).toBeInTheDocument();
        } else {
          expect(exploring, name).toBe("Exploring: the whole demo world");
          expect(screen.getByRole("link", { name: "Choose a path" })).toBeInTheDocument();
          expect(
            within(screen.getByRole("navigation", { name: "Judge demo" })).queryByRole("link", {
              name: /^Back to /,
            }),
          ).toBeNull();
          expect(
            hrefs().some((h) => h.includes("path=")),
            name,
          ).toBe(false);
        }
        expectNoBlankLabels(`${label} / ${name}`);
        expectOnlyDemoNavigation(expected);
        unmount();
      }
    });
  }
});
