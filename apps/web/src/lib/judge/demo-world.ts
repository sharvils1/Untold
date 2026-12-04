/**
 * Read-only data for the public judge demo (/judges/demo/*).
 *
 * Everything here reads the API's PUBLIC profile endpoint, which needs no credentials and returns
 * only what a person chose to publish. It never touches the signed-in user's data, never calls the
 * authenticated API client, and never writes.
 *
 * Two guards keep a real person from ever appearing in the judge demo:
 * 1. Only handles on the demo allowlist (`DEMO_HANDLES`) are ever requested.
 * 2. A profile is shown only if its introduction carries the seed's "Demo account." marker. If the
 *    demo was never seeded on this server and a real person happened to claim one of these handles,
 *    their page is treated as absent, not shown as a fictional person.
 */
import { cache } from "react";
import { getPublicProfile } from "@/lib/api/public";
import type { PublicProfileBody } from "@/lib/api/types";
import { DEMO_HANDLES } from "@/lib/demo";
import { FIXTURE_PEOPLE } from "./demo-fixture";

export const DEMO_MARKER = "Demo account.";

export const CATEGORY_LABEL: Record<string, string> = {
  interest: "interest",
  value: "value",
  strength: "strength",
  communication_style: "communication style",
  creative_expression: "creative expression",
  goal: "goal",
  personality_trait: "personality trait",
  archetype: "archetype",
  custom: "in their words",
};

export interface DemoPerson {
  handle: string;
  profile: PublicProfileBody;
  source: DemoSource;
}

export type DemoLoad =
  | { status: "ok"; profile: PublicProfileBody; source: DemoSource }
  | { status: "absent" }
  | { status: "unavailable" };

/** Where a demo profile came from: the live public API, or the bundled static fixture. */
export type DemoSource = "api" | "fixture";

export interface DemoWorld {
  /** "mixed" when the API supplied some people and the bundled fixture filled the rest. */
  source: DemoSource | "mixed";
  people: DemoPerson[];
  /** Allowlisted handles that are not published (or not demo accounts) on this server. */
  absent: string[];
  /** True when the API could not be reached for at least one handle. */
  unavailable: boolean;
}

export function isDemoHandle(handle: string): boolean {
  return DEMO_HANDLES.includes(handle.toLowerCase());
}

const fetchApiPerson = cache(async (handle: string): Promise<DemoLoad> => {
  if (!isDemoHandle(handle)) return { status: "absent" };
  const result = await getPublicProfile(handle.toLowerCase());
  if (result.status === "unavailable") return { status: "unavailable" };
  if (result.status !== "ok") return { status: "absent" };
  if (!result.profile.introduction?.startsWith(DEMO_MARKER)) return { status: "absent" };
  return { status: "ok", profile: result.profile, source: "api" };
});

/**
 * Reads the API only. Cards and avatar pages use this: they need real published cards and
 * portraits, so they show an honest empty state rather than the fixture.
 */
export const loadDemoWorld = cache(async (): Promise<DemoWorld> => {
  const loaded = await Promise.all(
    DEMO_HANDLES.map(async (handle) => [handle, await fetchApiPerson(handle)] as const),
  );
  const people: DemoPerson[] = [];
  const absent: string[] = [];
  let unavailable = false;
  for (const [handle, result] of loaded) {
    if (result.status === "ok") people.push({ handle, profile: result.profile, source: "api" });
    else {
      absent.push(handle);
      if (result.status === "unavailable") unavailable = true;
    }
  }
  return { source: "api", people, absent, unavailable };
});

/**
 * API first, then the bundled fictional fixture for any allowlisted handle the API did not supply
 * as a demo account (unseeded, unreachable, or held by a real user). Each person carries its own
 * `source`; `world.source` summarises. Only allowlisted fixture handles are ever added, so no
 * arbitrary or real user can appear.
 */
export const loadDemoCommunity = cache(async (): Promise<DemoWorld> => {
  const world = await loadDemoWorld();
  const have = new Set(world.people.map((p) => p.handle));
  const fill = FIXTURE_PEOPLE.filter((p) => isDemoHandle(p.handle) && !have.has(p.handle));
  if (fill.length === 0) return world;
  const filled = new Set(fill.map((p) => p.handle));
  const order = (h: string) => DEMO_HANDLES.indexOf(h);
  const people = [...world.people, ...fill].sort((a, b) => order(a.handle) - order(b.handle));
  return {
    source: world.people.length === 0 ? "fixture" : "mixed",
    people,
    absent: world.absent.filter((h) => !filled.has(h)),
    unavailable: false,
  };
});

export const loadDemoPerson = cache(async (handle: string): Promise<DemoLoad> => {
  const viaApi = await fetchApiPerson(handle);
  if (viaApi.status === "ok" || !isDemoHandle(handle)) return viaApi;
  const found = FIXTURE_PEOPLE.find((p) => p.handle === handle.toLowerCase());
  return found ? { status: "ok", profile: found.profile, source: "fixture" } : viaApi;
});

export function displayName(profile: PublicProfileBody): string {
  return profile.display_name ?? `@${profile.handle}`;
}

export interface Shared {
  statements: { category: string; label: string }[];
  interests: { id: string; label: string }[];
}

/** What two published profiles have in common, computed from public fields only. */
export function sharedBetween(a: PublicProfileBody, b: PublicProfileBody): Shared {
  const mine = new Set(a.attributes.map((x) => `${x.category}|${x.label.toLowerCase()}`));
  const seen = new Set<string>();
  const statements: Shared["statements"] = [];
  for (const x of b.attributes) {
    const key = `${x.category}|${x.label.toLowerCase()}`;
    if (mine.has(key) && !seen.has(key)) {
      seen.add(key);
      statements.push({ category: x.category, label: x.label });
    }
  }
  const mineInterests = new Set(a.interests.map((i) => i.id));
  const interests = b.interests.filter((i) => mineInterests.has(i.id));
  return { statements, interests };
}

export function reasonsFor(perspective: PublicProfileBody, other: PublicProfileBody): string[] {
  const shared = sharedBetween(perspective, other);
  const who = displayName(perspective);
  return [
    ...shared.statements.map(
      (s) =>
        `${who} and ${displayName(other)} both: ${s.label} (${CATEGORY_LABEL[s.category] ?? s.category})`,
    ),
    ...shared.interests.map((i) => `Both chose the interest ${i.label}`),
  ];
}

export interface Thread {
  key: string;
  kind: "statement" | "interest";
  label: string;
  detail: string;
  handles: string[];
}

/** Statements and interests that two or more demo people share, largest first. */
export function threads(people: DemoPerson[]): Thread[] {
  const map = new Map<string, Thread>();
  const add = (
    key: string,
    kind: Thread["kind"],
    label: string,
    detail: string,
    handle: string,
  ) => {
    const t = map.get(key) ?? { key, kind, label, detail, handles: [] };
    if (!t.handles.includes(handle)) t.handles.push(handle);
    map.set(key, t);
  };
  for (const { handle, profile } of people) {
    for (const a of profile.attributes) {
      add(
        `s|${a.category}|${a.label.toLowerCase()}`,
        "statement",
        a.label,
        CATEGORY_LABEL[a.category] ?? a.category,
        handle,
      );
    }
    for (const i of profile.interests) add(`i|${i.id}`, "interest", i.label, "interest", handle);
  }
  return [...map.values()]
    .filter((t) => t.handles.length >= 2)
    .sort((a, b) => b.handles.length - a.handles.length || a.label.localeCompare(b.label));
}

export const demoHref = (route: string, path?: string | null): string => {
  const [base, hash] = route.split("#");
  const query = path ? `?path=${encodeURIComponent(path)}` : "";
  return `/judges/demo/${base}${query}${hash ? `#${hash}` : ""}`;
};
