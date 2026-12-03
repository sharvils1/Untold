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
}

export type DemoLoad =
  { status: "ok"; profile: PublicProfileBody } | { status: "absent" } | { status: "unavailable" };

export interface DemoWorld {
  people: DemoPerson[];
  /** Allowlisted handles that are not published (or not demo accounts) on this server. */
  absent: string[];
  /** True when the API could not be reached for at least one handle. */
  unavailable: boolean;
}

export function isDemoHandle(handle: string): boolean {
  return DEMO_HANDLES.includes(handle.toLowerCase());
}

export const loadDemoPerson = cache(async (handle: string): Promise<DemoLoad> => {
  if (!isDemoHandle(handle)) return { status: "absent" };
  const result = await getPublicProfile(handle.toLowerCase());
  if (result.status === "unavailable") return { status: "unavailable" };
  if (result.status !== "ok") return { status: "absent" };
  if (!result.profile.introduction?.startsWith(DEMO_MARKER)) return { status: "absent" };
  return { status: "ok", profile: result.profile };
});

export const loadDemoWorld = cache(async (): Promise<DemoWorld> => {
  const loaded = await Promise.all(
    DEMO_HANDLES.map(async (handle) => [handle, await loadDemoPerson(handle)] as const),
  );
  const people: DemoPerson[] = [];
  const absent: string[] = [];
  let unavailable = false;
  for (const [handle, result] of loaded) {
    if (result.status === "ok") people.push({ handle, profile: result.profile });
    else {
      absent.push(handle);
      if (result.status === "unavailable") unavailable = true;
    }
  }
  return { people, absent, unavailable };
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
