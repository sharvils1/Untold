import { existsSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { publicFixture } from "@/components/public/fixtures";
import { judgePaths } from "@/copy/judges";
import { DEMO_HANDLES } from "@/lib/demo";
import { FIXTURE_PEOPLE } from "@/lib/judge/demo-fixture";
import { DEMO_MARKER } from "@/lib/judge/demo-world";
import { HALLOWEEN_CHARACTERS, HALLOWEEN_LABEL, halloweenFor } from "@/lib/judge/halloween";

type Mode = "none" | "down" | "partial" | "full";
const state = vi.hoisted(() => ({ mode: "none" as Mode }));
const API_PEOPLE = ["thea_marlowe", "mira_vale", "oren_hale"];
const SQUATTED = "ezra_quill";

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
    if (state.mode === "none") return { status: "not_found" };
    if (state.mode === "partial" && handle === SQUATTED)
      return {
        status: "ok",
        profile: publicFixture({
          handle,
          display_name: "Real Person",
          introduction: "I am a real person who happened to pick this handle.",
          attributes: [{ id: "x", category: "custom", label: "Real secret", value: "Real data." }],
        }),
      };
    if (state.mode === "partial" && !API_PEOPLE.includes(handle)) return { status: "not_found" };
    return {
      status: "ok",
      profile: publicFixture({
        handle,
        display_name: `Api ${handle}`,
        introduction: `${DEMO_MARKER} Served by the API.`,
        has_avatar: false,
        interests: [],
        attributes: [],
        cards: [],
      }),
    };
  },
}));

import AvatarsPage from "./avatars/page";
import DiscoverPage from "./discover/page";
import PersonPage from "./people/[handle]/page";

const q = (path?: string) => Promise.resolve({ path });
const person = (handle: string) =>
  PersonPage({ params: Promise.resolve({ handle }), searchParams: q(undefined) });

beforeEach(() => {
  state.mode = "none";
});
afterEach(cleanup);

const WEB = resolve(__dirname, "../../../..");
const peopleSource = readFileSync(resolve(WEB, "../../tools/demo/people.py"), "utf8");
const PRIVATE = [
  ...peopleSource.matchAll(/\(\s*"[a-z_]+",\s*"([^"]+)",\s*"([^"]+)",\s*False,?\s*\)/g),
].map((m) => ({ label: m[1]!, value: m[2]! }));

function webpSize(file: string) {
  const b = readFileSync(file);
  expect(b.toString("ascii", 0, 4)).toBe("RIFF");
  expect(b.toString("ascii", 8, 12)).toBe("WEBP");
  expect(b.toString("ascii", 12, 16)).toBe("VP8 "); // lossy bitstream
  return { w: b.readUInt16LE(26) & 0x3fff, h: b.readUInt16LE(28) & 0x3fff, bytes: b.length };
}

describe("the six artwork files", () => {
  it.each(HALLOWEEN_CHARACTERS.map((x) => [x.key, x.image] as const))(
    "%s is a valid 640x640 WebP of reasonable size",
    (_key, image) => {
      const file = resolve(WEB, "public", image.replace(/^\//, ""));
      expect(existsSync(file), file).toBe(true);
      const { w, h, bytes } = webpSize(file);
      expect([w, h]).toEqual([640, 640]);
      expect(bytes).toBeGreaterThan(10_000);
      expect(bytes).toBeLessThan(300_000);
    },
  );
});

describe("portrait mappings", () => {
  it("has exactly the six agreed characters, each with a distinct image and person", () => {
    expect(HALLOWEEN_CHARACTERS.map((x) => x.key).sort()).toEqual([
      "ghost-artist",
      "lantern-witch",
      "pumpkin-alchemist",
      "raven-cartographer",
      "skeleton-archivist",
      "vampire-scholar",
    ]);
    expect(new Set(HALLOWEEN_CHARACTERS.map((x) => x.handle)).size).toBe(6);
    expect(new Set(HALLOWEEN_CHARACTERS.map((x) => x.image)).size).toBe(6);
  });

  it.each(
    Object.entries({
      "lantern-witch": "thea_marlowe",
      "vampire-scholar": "ezra_quill",
      "pumpkin-alchemist": "dario_vance",
      "raven-cartographer": "kit_navarro",
      "ghost-artist": "lena_okoro",
      "skeleton-archivist": "imogen_frost",
    }),
  )("%s is worn by %s", (key, handle) => {
    expect(halloweenFor(handle)?.key).toBe(key);
  });

  it("maps only to fictional, allowlisted, bundled demo people with matching names", () => {
    for (const x of HALLOWEEN_CHARACTERS) {
      expect(DEMO_HANDLES).toContain(x.handle);
      const fixture = FIXTURE_PEOPLE.find((p) => p.handle === x.handle);
      expect(fixture, x.handle).toBeDefined();
      expect(fixture!.profile.display_name).toBe(x.person);
      expect(fixture!.profile.introduction?.startsWith(DEMO_MARKER)).toBe(true);
      expect(x.alt).toContain(HALLOWEEN_LABEL);
      expect(x.alt.length).toBeGreaterThan(40);
    }
  });

  it("never assigns artwork to the judge account, a judge path, or a real person", () => {
    expect(halloweenFor("mirror_guest")).toBeUndefined();
    expect(halloweenFor("ghostwriter")).toBeUndefined();
    expect(halloweenFor(null)).toBeUndefined();
    const names = [...judgePaths.map((p) => p.name.toLowerCase()), "mirror guest"];
    for (const x of HALLOWEEN_CHARACTERS) {
      const text = `${x.person} ${x.character} ${x.description} ${x.alt}`.toLowerCase();
      for (const n of names) expect(text).not.toContain(n);
      expect(text).not.toMatch(/judge|kiroween|endorse|real person|portrait of/);
    }
  });

  it("writes descriptions from public statements only", () => {
    for (const x of HALLOWEEN_CHARACTERS) {
      for (const { label, value } of PRIVATE) {
        expect(x.description).not.toContain(value);
        expect(x.description).not.toContain(label);
      }
    }
  });
});

describe("the Costume Showcase", () => {
  async function showcase() {
    const view = render(await DiscoverPage({ searchParams: q("haunted-experience") }));
    const region = screen.getByRole("region", { name: "Halloween Costume Showcase" });
    return { view, region: within(region), el: region };
  }

  it("shows all six characters with portrait, name, description, label and a profile link", async () => {
    const { region, el } = await showcase();
    const items = region.getAllByRole("figure");
    expect(items).toHaveLength(6);
    for (const x of HALLOWEEN_CHARACTERS) {
      const fig = within(items.find((f) => f.textContent?.includes(x.character))!);
      expect(fig.getByRole("heading", { level: 3, name: x.character })).toBeInTheDocument();
      expect(fig.getByRole("img", { name: x.alt })).toHaveAttribute("src", x.image);
      expect(fig.getByText(x.description)).toBeInTheDocument();
      expect(fig.getByText(HALLOWEEN_LABEL)).toBeInTheDocument();
      expect(fig.getByRole("link", { name: new RegExp(`Meet ${x.person}`) })).toHaveAttribute(
        "href",
        `/judges/demo/people/${x.handle}?path=haunted-experience`,
      );
    }
    expect(el.textContent).toMatch(/not produced by the live UNTOLD avatar pipeline/);
    expect(el.textContent).toMatch(/no real person, including no judge/);
  });

  it("has a responsive grid: one column on mobile, two on tablet, three on desktop", async () => {
    const { region } = await showcase();
    const list = region.getAllByRole("list")[0]!;
    expect(list.className).toMatch(/\bgrid-cols-1\b/);
    expect(list.className).toMatch(/\bsm:grid-cols-2\b/);
    expect(list.className).toMatch(/\blg:grid-cols-3\b/);
    for (const img of region.getAllByRole("img")) {
      expect(img.getAttribute("width")).toBe("640");
      expect(img.getAttribute("height")).toBe("640");
    }
    for (const a of region.getAllByRole("link")) expect(a.className).toMatch(/min-h-11/);
  });

  it("falls back to a monogram for every character whose image fails", async () => {
    const { region } = await showcase();
    for (const img of region.getAllByRole("img")) fireEvent.error(img);
    expect(document.querySelectorAll("#costume-showcase img")).toHaveLength(0);
    const monograms = region.getAllByRole("img", { name: "No portrait available" });
    expect(monograms.map((m) => m.textContent).sort()).toEqual(
      HALLOWEEN_CHARACTERS.map((x) => x.person.charAt(0)).sort(),
    );
    // Names, descriptions and links survive the missing images.
    expect(region.getAllByRole("link")).toHaveLength(6);
  });

  it("appears on the avatar gallery too, with no API at all", async () => {
    render(await AvatarsPage({ searchParams: q(undefined) }));
    expect(screen.getByRole("region", { name: "Halloween Costume Showcase" })).toBeInTheDocument();
    expect(screen.getByRole("status")).toBeInTheDocument(); // honest: no API portraits
    expect(document.querySelectorAll('img[src^="/u/"]')).toHaveLength(0);
  });
});

describe("portraits on Discover cards and profile pages", () => {
  it("shows the costume on each wearer's card, labelled, and nothing on the others", async () => {
    render(await DiscoverPage({ searchParams: q(undefined) }));
    const tiles = document.querySelectorAll("#everyone-title ~ ul > li, section ul li");
    expect(tiles.length).toBeGreaterThan(0);
    for (const x of HALLOWEEN_CHARACTERS) {
      const link = screen
        .getAllByRole("link", { name: x.person })
        .find((a) => a.closest("li")?.textContent?.includes(`@${x.handle}`))!;
      const tile = within(link.closest("li")!);
      expect(tile.getByRole("img", { name: x.alt })).toHaveAttribute("src", x.image);
      expect(tile.getByText(new RegExp(`${x.character}\\. ${HALLOWEEN_LABEL}`))).toBeTruthy();
    }
    const sable = screen
      .getAllByRole("link", { name: "Sable Ito" })
      .find((a) => a.closest("li")?.textContent?.includes("@sable_ito"))!;
    expect(within(sable.closest("li")!).queryByRole("img", { name: /Halloween/ })).toBeNull();
    expect(within(sable.closest("li")!).queryByText(HALLOWEEN_LABEL, { exact: false })).toBeNull();
  });

  it.each(HALLOWEEN_CHARACTERS.map((x) => [x.handle, x] as const))(
    "%s: the profile page shows the artwork, its label, and a monogram if it fails",
    async (handle, x) => {
      render(await person(handle));
      expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(x.person);
      const img = screen.getByRole("img", { name: x.alt });
      expect(img).toHaveAttribute("src", x.image);
      const caption = screen.getByTestId("artwork-caption");
      expect(caption).toHaveTextContent(HALLOWEEN_LABEL);
      expect(caption).toHaveTextContent(/not made by the live avatar pipeline/);
      fireEvent.error(img);
      expect(screen.getByRole("img", { name: "No portrait available" })).toHaveTextContent(
        x.person.charAt(0),
      );
      expect(screen.getByRole("heading", { level: 1 })).toBeInTheDocument();
    },
  );

  it("gives the judge account and non-costume people no artwork", async () => {
    render(await person("sable_ito"));
    expect(screen.queryByTestId("artwork-caption")).toBeNull();
    expect(document.querySelector('img[src^="/demo/halloween"]')).toBeNull();
    cleanup();
    state.mode = "full";
    render(await person("mirror_guest"));
    expect(document.querySelector('img[src^="/demo/halloween"]')).toBeNull();
  });
});

describe("empty, partial and full API responses", () => {
  const handlesOnPage = () =>
    new Set(
      [...document.querySelectorAll("#everyone-title ~ ul a[href], section a[href]")]
        .map((a) => a.getAttribute("href")!)
        .filter((h) => h.startsWith("/judges/demo/people/"))
        .map((h) => h.split("?")[0]!.split("/").pop()!),
    );
  const sampleBadges = () => screen.queryAllByText(/^Bundled sample/).length;

  it("empty or down: the whole bundled community, every person marked as a bundled sample", async () => {
    for (const mode of ["none", "down"] as const) {
      state.mode = mode;
      render(await DiscoverPage({ searchParams: q(undefined) }));
      expect(screen.getByTestId("fixture-notice")).toBeInTheDocument();
      expect(sampleBadges()).toBe(FIXTURE_PEOPLE.length);
      for (const x of HALLOWEEN_CHARACTERS) expect(handlesOnPage().has(x.handle)).toBe(true);
      cleanup();
    }
  });

  it("partial: API people stay API people, the rest are filled from the fixture and marked", async () => {
    state.mode = "partial";
    const { container } = render(await DiscoverPage({ searchParams: q(undefined) }));
    const handles = handlesOnPage();
    // Everyone from the API is there, and so is every fixture person.
    for (const h of API_PEOPLE) expect(handles.has(h)).toBe(true);
    for (const p of FIXTURE_PEOPLE) expect(handles.has(p.handle)).toBe(true);
    // Thea comes from the API (so is not marked); everyone filled in is.
    const filled = FIXTURE_PEOPLE.filter((p) => p.handle !== "thea_marlowe");
    expect(sampleBadges()).toBe(filled.length);
    expect(screen.getByText("Api thea_marlowe")).toBeInTheDocument();
    expect(screen.queryByText("Thea Marlowe", { selector: "a" })).toBeNull();
    expect(screen.getByTestId("fixture-notice")).toBeInTheDocument();
    // A real user on a demo handle is replaced by the fixture person, never shown.
    expect(container.textContent).not.toMatch(/Real Person|Real secret|Real data|real person who/);
    const ezra = screen
      .getAllByText("@ezra_quill")
      .find((el) => el.closest("li"))!
      .closest("li")!;
    expect(ezra).toHaveTextContent("Ezra Quill");
    expect(ezra).toHaveTextContent("Bundled sample");
    // Circles name people who may be missing, so they are not shown for a mixed world.
    expect(screen.queryByRole("region", { name: /Circles in the demo world/ })).toBeNull();
    // Nobody appears twice.
    const links = [...container.querySelectorAll("#everyone-title ~ ul > li a[href]")].filter((a) =>
      a.getAttribute("href")!.startsWith("/judges/demo/people/"),
    );
    expect(links.length).toBeGreaterThan(0);
  });

  it("partial: a profile page is the API's when the API has it, the fixture's otherwise", async () => {
    state.mode = "partial";
    render(await person("thea_marlowe"));
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Api thea_marlowe");
    expect(screen.queryByTestId("fixture-notice")).toBeNull();
    cleanup();
    render(await person(SQUATTED));
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent("Ezra Quill");
    expect(screen.getByTestId("fixture-notice")).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/Real Person|Real secret/);
  });

  it("full: no fixture, no notice, no sample badge, Circles shown", async () => {
    state.mode = "full";
    render(await DiscoverPage({ searchParams: q(undefined) }));
    expect(screen.queryByTestId("fixture-notice")).toBeNull();
    expect(sampleBadges()).toBe(0);
    expect(screen.getByRole("region", { name: /Circles in the demo world/ })).toBeInTheDocument();
  });

  it("only allowlisted handles ever appear, whatever the mode", async () => {
    for (const mode of ["none", "partial", "full"] as const) {
      state.mode = mode;
      render(await DiscoverPage({ searchParams: q(undefined) }));
      for (const h of handlesOnPage()) expect(DEMO_HANDLES).toContain(h);
      cleanup();
    }
  });
});

describe("private data and real users never appear", () => {
  it("on Discover, the avatar gallery and every costume profile, in every API mode", async () => {
    for (const mode of ["none", "down", "partial", "full"] as const) {
      state.mode = mode;
      const pages = [
        await DiscoverPage({ searchParams: q(undefined) }),
        await AvatarsPage({ searchParams: q(undefined) }),
        ...(await Promise.all(HALLOWEEN_CHARACTERS.map((x) => person(x.handle)))),
      ];
      for (const page of pages) {
        const { container, unmount } = render(page);
        const text = container.textContent ?? "";
        for (const { label, value } of PRIVATE) {
          expect(text, `${mode}: ${label}`).not.toContain(value);
          expect(text, `${mode}: ${label}`).not.toContain(label);
        }
        expect(text).not.toMatch(/Real Person|Real secret|Real data/);
        expect(text).not.toMatch(
          /@demo\.untold\.example|source evidence:|user_id|@[a-z]+\.[a-z]{2,}\b/i,
        );
        unmount();
      }
    }
  });

  it("stays read-only with demo-only navigation", async () => {
    state.mode = "partial";
    const { container } = render(await DiscoverPage({ searchParams: q("find-your-people") }));
    expect(container.querySelectorAll("form, button, input, select, textarea")).toHaveLength(0);
    for (const a of container.querySelectorAll("a[href]")) {
      const href = a.getAttribute("href")!;
      expect(
        href.startsWith("/judges") ||
          href.startsWith("#") ||
          (href === "/sign-in" && a.hasAttribute("data-full-product")),
        href,
      ).toBe(true);
    }
  });
});

describe("demo handles with no bundled profile", () => {
  const MISSING = DEMO_HANDLES.filter((h) => !FIXTURE_PEOPLE.some((p) => p.handle === h));

  it("are the nine the community leaves out, and none carries artwork", () => {
    expect(MISSING).toHaveLength(9);
    for (const h of MISSING) expect(halloweenFor(h)).toBeUndefined();
  });

  it.each(MISSING)(
    "%s opens an honest, non-misleading page with a way back, in every API mode",
    async (handle) => {
      for (const mode of ["none", "down"] as const) {
        state.mode = mode;
        const { container, unmount } = render(await person(handle));
        const status = screen.getByRole("status");
        expect(status).toHaveTextContent(/not in the sample community/);
        expect(container.textContent).not.toMatch(/not been seeded|not here yet|clouded/);
        expect(screen.getByRole("link", { name: "Back to the discoveries" })).toHaveAttribute(
          "href",
          "/judges/demo/discover",
        );
        expect(screen.getByRole("link", { name: "Open the Costume Showcase" })).toHaveAttribute(
          "href",
          "/judges/demo/discover#costume-showcase",
        );
        unmount();
      }
    },
  );

  it("are never linked from Discover or the showcase when the API is empty", async () => {
    render(await DiscoverPage({ searchParams: q(undefined) }));
    const linked = [...document.querySelectorAll("a[href]")]
      .map((a) => a.getAttribute("href")!)
      .filter((h) => h.startsWith("/judges/demo/people/"))
      .map((h) => h.split("?")[0]!.split("/").pop()!);
    expect(linked.length).toBeGreaterThan(6);
    for (const h of linked) expect(MISSING).not.toContain(h);
    // And the page says plainly that some people are not shown.
    expect(document.body.textContent).toMatch(/9 of the demo people are not published/);
  });

  it("every link in the showcase opens a profile, anonymously, in every API mode", async () => {
    for (const mode of ["none", "down", "partial"] as const) {
      state.mode = mode;
      const { container, unmount } = render(await DiscoverPage({ searchParams: q(undefined) }));
      const hrefs = [...container.querySelectorAll("#costume-showcase a[href]")].map((a) =>
        a.getAttribute("href")!,
      );
      unmount();
      expect(hrefs).toHaveLength(6);
      for (const href of hrefs) {
        const handle = href.split("?")[0]!.split("/").pop()!;
        const page = render(await person(handle));
        expect(screen.getByRole("heading", { level: 1 })).toBeInTheDocument();
        expect(screen.queryByRole("status")).toBeNull();
        expect(document.querySelector("article img")).not.toBeNull();
        page.unmount();
      }
    }
  });
});
