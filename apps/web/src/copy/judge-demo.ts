/**
 * Copy and curation for the public judge demo (/judges/demo/*).
 *
 * The reconciliation walkthrough comes from `judge-demo.generated.json`, produced by
 * tools/demo/export_judge_demo.py from the seeded SYNTHETIC replies and the real reconciliation
 * engine. A pytest drift check keeps the file current. Nothing in it comes from a real account.
 */
import fixture from "./judge-demo.generated.json";
import { judgePaths } from "./judges";

export interface DemoClaim {
  provider: string;
  label: string;
  value: string;
  basis: string;
  confidence: number;
  evidence_kind: string;
  evidence: string;
}
export interface DemoGroup {
  key: string;
  kind: "contradiction" | "variation" | "agreement" | "unique";
  category: string;
  title: string;
  reason: string;
  ambiguity: string[];
  claims: DemoClaim[];
  not_mentioned_by: string[];
  decision: {
    action: "accept" | "edit" | "keep_multiple" | "defer";
    added: string[];
    label?: string;
    value?: string;
  };
  outcome: "public" | "private" | "undecided";
}
export interface DemoSourceRow {
  id: string;
  category: string;
  label: string;
  value: string;
  confidence: number;
  evidence_kind: string;
  evidence: string;
  review: { status: "confirmed" | "edited" | "rejected"; label: string; value: string };
}
export interface DemoCircle {
  name: string;
  description: string;
  visibility: "public" | "private";
  owner: string;
  members: string[];
  pending: string[];
}
export interface JudgeDemoFixture {
  synthetic: true;
  judge_handle: string;
  sources: { provider: string; name: string; rows: DemoSourceRow[] }[];
  groups: DemoGroup[];
  summary: Record<
    "contradiction" | "variation" | "agreement" | "unique" | "decided" | "deferred",
    number
  >;
  circles: DemoCircle[];
}

export const judgeDemo = fixture as unknown as JudgeDemoFixture;

export const demoCopy = {
  banner:
    "A fictional demo world. Every person here is invented for UNTOLD, and the two source replies are synthetic samples, not output from a real assistant. Everything is read-only: nothing on these pages can be changed.",
  nav: {
    label: "Judge demo",
    paths: "All paths",
    noPath: "Exploring: the whole demo world",
    choosePath: "Choose a path",
    discover: "Discoveries",
    reconcile: "Reconciliation",
    cards: "Cards",
    avatars: "Avatars",
    enter: "Enter the full product",
  },
  notSeeded: {
    title: "The demo world is not here yet",
    body: "This server has not been seeded with the fictional community, so there is nothing honest to show. Nothing is made up to fill the space.",
  },
  notInSample: {
    title: "This person is not in the sample community",
    body: "This fictional person is not published on this server, and they are not one of the bundled sample profiles either. The people you can open are on the discoveries page, and the Costume Showcase links to six of them.",
  },
  showcase: {
    eyebrow: "Haunted Mirror costume contest",
    title: "Halloween Costume Showcase",
    lead: "Everyone in the mirror has an identity of their own, and an identity can wear a costume. Six fictional people stepped in as a character each. Open a profile to see who is behind the costume.",
    honesty:
      "The six portraits are pre-made Halloween artwork, kept in this app as image files. They were not produced by the live UNTOLD avatar pipeline for this page, and they show no real person, including no judge. Each character belongs to a fictional demo profile.",
  },
  sampleBadge: "Bundled sample",
  sampleBadgeTitle: "Bundled with the app and shown read-only. Not fetched from the live API.",
  fixtureNotice:
    "Sample community. The live demo API has not published some or all of these fictional people, so the missing ones are bundled with the app and shown read-only, each marked Bundled sample. Bundled profiles were not fetched from the API. Every person here is made up; there is no real user data, no private statement and no source evidence.",
  unavailable: {
    title: "The mirror is clouded",
    body: "The public profiles could not be loaded right now. Try again in a moment.",
  },
} as const;

export interface DemoLens {
  /** A published demo person whose point of view the shared reasons are written from. */
  perspective: string;
  featured: string[];
  discoverTitle: string;
  discoverLead: string;
  featuredHeading: string;
}

const DEFAULT_LENS: DemoLens = {
  perspective: "mira_vale",
  featured: ["mirror_guest", "mira_vale", "kit_navarro"],
  discoverTitle: "The demo world, curated",
  discoverLead:
    "Fictional people, found by who they are. Each one appears with a reason read from what they chose to publish.",
  featuredHeading: "A good place to start",
};

/** One lens per judge path: the same fictional population, a different emphasis. */
export const demoLenses: Record<string, DemoLens> = {
  "impossible-idea": {
    perspective: "mirror_guest",
    featured: ["mirror_guest", "mira_vale", "ines_calloway"],
    discoverTitle: "One person, two assistants, a world around them",
    discoverLead:
      "The Mirror Guest is the case study: an identity assembled from two sources and decided by a person. Around them are people whose identities were written, not reconciled.",
    featuredHeading: "The case study and two contrasts",
  },
  "haunted-experience": {
    perspective: "thea_marlowe",
    featured: ["thea_marlowe", "sable_ito", "ezra_quill", "mirror_guest"],
    discoverTitle: "Faces in the mirror",
    discoverLead:
      "Every person chose a look for their cards, and some chose a portrait. These are the ones to see first.",
    featuredHeading: "Cards and portraits",
  },
  "find-your-people": {
    perspective: "mira_vale",
    featured: ["mira_vale", "kit_navarro", "rowan_pike", "ines_calloway"],
    discoverTitle: "Found through who they are",
    discoverLead:
      "Read from Mira Vale's point of view: each reason is something the two of them both published. Then look at the threads that run between everyone, and at the Circles.",
    featuredHeading: "Close to Mira Vale",
  },
  "behind-the-mirror": {
    perspective: "mirror_guest",
    featured: ["mirror_guest", "mira_vale"],
    discoverTitle: "The seeded world, as the API publishes it",
    discoverLead:
      "These are real published profiles created by the demo seed through the public API, and read back through the public API. Nothing is hand-written into the page.",
    featuredHeading: "Two seeded profiles",
  },
  "simplicity-by-design": {
    perspective: "mirror_guest",
    featured: ["mirror_guest", "oren_hale", "juniper_ash"],
    discoverTitle: "Plain reasons, plain pages",
    discoverLead:
      "Each person appears with a sentence you can read, and each page shows only what its owner chose to publish.",
    featuredHeading: "Three plain pages",
  },
  "under-the-hood": {
    perspective: "mira_vale",
    featured: ["mirror_guest", "mira_vale"],
    discoverTitle: "Real profiles from a running API",
    discoverLead:
      "Every profile below was fetched from the public API when you opened the page. The people page for each lists the fields the API sent.",
    featuredHeading: "Fetched live",
  },
};

/**
 * The path a judge came from, as a URL can carry it: missing, empty, repeated (an array), in any
 * case, or simply not one of the six. Anything that is not exactly one known path is "no path",
 * and the pages then say so, instead of showing a blank or half-made label.
 */
export function normalizePath(raw: string | string[] | undefined | null): string | null {
  const value = (Array.isArray(raw) ? raw[0] : raw)?.trim().toLowerCase();
  return judgePaths.find((p) => p.slug === value)?.slug ?? null;
}

export function lensFor(path: string | string[] | undefined | null): {
  slug: string | null;
  lens: DemoLens;
} {
  const slug = normalizePath(path);
  return { slug, lens: (slug && demoLenses[slug]) || DEFAULT_LENS };
}

export const providerName = (provider: string): string =>
  provider === "chatgpt" ? "ChatGPT" : provider === "claude" ? "Claude" : provider;
