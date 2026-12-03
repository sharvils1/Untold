/**
 * The judge guide: six paths through UNTOLD. Data only. The pages render it.
 *
 * Rules for editing this file:
 * - Every step stays inside the public, read-only judge demo (`demo`) or points at a repository file
 *   (`repo`). No step may lead to a signed-in screen: the full product is entered only through the
 *   explicit "Enter the full product" button.
 * - A test checks `repo` paths exist and that every `demo` href is a real demo route.
 * - Claims about Kiro must match docs/kiro-usage/README.md ("Verified", "Configured", "Not used").
 * - Nobody here is a real person. The paths are inspired by what judging looks for, and say so.
 */

export const REPO_URL = "https://github.com/sharvils1/Untold";
export const repoLink = (path: string) =>
  path.endsWith("/") ? `${REPO_URL}/tree/main/${path}` : `${REPO_URL}/blob/main/${path}`;

export const JUDGE_HANDLE = "mirror_guest";

export type StepKind = "demo" | "repo";

export interface JudgeStep {
  title: string;
  text: string;
  kind: StepKind;
  /** `demo`: a route under /judges/demo (optionally with #anchor). `repo`: a repository path. */
  href: string;
  cta: string;
}

export interface Capability {
  name: string;
  status: "Verified" | "Configured" | "Not used" | "Real" | "Local only";
  note: string;
}

export interface JudgePath {
  slug: string;
  name: string;
  lens: string;
  tagline: string;
  pitch: string;
  steps: readonly JudgeStep[];
  notice: readonly string[];
  capabilitiesTitle?: string;
  capabilities?: readonly Capability[];
}

/** The routes a `demo` step may use (everything under /judges/demo). */
export const DEMO_ROUTES = [
  "discover",
  "reconcile",
  "cards",
  "avatars",
  `people/${JUDGE_HANDLE}`,
  "people/mira_vale",
] as const;

/** A demo step's link, carrying the path the judge came from so the pages can say so. */
export function stepHref(step: JudgeStep, pathSlug: string): string {
  if (step.kind === "repo") return repoLink(step.href);
  const [route = "", hash] = step.href.split("#");
  return `/judges/demo/${route}?path=${encodeURIComponent(pathSlug)}${hash ? `#${hash}` : ""}`;
}

export const judgeIntro = {
  eyebrow: "A guide for the judges",
  title: "Welcome, guest of the mirror.",
  sentence:
    "UNTOLD is an identity-first social network: your AI assistants describe what they have noticed about you, you correct and confirm it, and then you choose what to show.",
  idea: "People find each other through who they are, not through what they post. There is no feed and no follower count. Every statement carries its evidence, every decision is yours, and nothing is public until you say so.",
  enter: "Enter the full product",
  enterSignedIn: "Return to the product",
  choose: "Choose a path",
  guestNote:
    "No account is needed. Every path opens a public, read-only demo built from a fictional community. When you want to try UNTOLD with your own identity, enter the full product.",
  honestTitle: "What you are looking at",
  honest: [
    {
      title: "Everyone inside is fictional.",
      text: "The community was written for this demo and is marked as such. No real person, no real conversation.",
    },
    {
      title: "Two source replies are synthetic.",
      text: "The guest's ChatGPT and Claude replies were written by us and say so in their evidence. UNTOLD never connects to either service.",
    },
    {
      title: "The demo is read-only.",
      text: "You can look at everything and change nothing. The paths are inspired by what judging looks for. They do not represent any judge.",
    },
  ],
} as const;

export const judgePaths: readonly JudgePath[] = [
  {
    slug: "impossible-idea",
    name: "The Impossible Idea",
    lens: "Innovation and impact",
    tagline: "Two assistants describe the same person. Where do they disagree?",
    pitch:
      "Most tools give you an answer. UNTOLD gives you a comparison. Two assistants each describe the guest from what they know. The mirror shows where they agree, where only one noticed something, and where they flatly contradict each other, and the guest decides what is true.",
    steps: [
      {
        title: "Read the two sources",
        text: "Two submissions, one from ChatGPT and one from Claude, both labelled synthetic. Each statement shows its evidence and what the guest decided about it.",
        kind: "demo",
        href: "reconcile#sources",
        cta: "Open the sources",
      },
      {
        title: "See agreement, variation and contradiction",
        text: "The reconciliation engine groups the statements. Look for the Planner against Improviser contradiction, the two different Hand-drawn maps, and the observations only one source made.",
        kind: "demo",
        href: "reconcile#groups",
        cta: "Open the comparison",
      },
      {
        title: "Read the identity the guest decided on",
        text: "Contradictions are resolved by a person, in their own words. This is the public page the decisions produced.",
        kind: "demo",
        href: `people/${JUDGE_HANDLE}`,
        cta: "Open the guest's page",
      },
      {
        title: "Meet the world around them",
        text: "Other fictional people whose identities were written, not reconciled, for contrast.",
        kind: "demo",
        href: "discover",
        cta: "Open the discoveries",
      },
    ],
    notice: [
      "An ordinary chatbot answers once and forgets. Here the answers are evidence, kept next to your decisions.",
      "Nothing from an assistant becomes part of the identity until the person confirms it.",
      "The comparison is deterministic: the same inputs always give the same groups.",
    ],
  },
  {
    slug: "haunted-experience",
    name: "The Haunted Experience",
    lens: "User experience and design",
    tagline: "A mirror that waits for you, and a gentle voice at every step.",
    pitch:
      "The Haunted Mirror is a launch theme, not a gimmick. It lives in design tokens and copy. See the faces and cards it makes, the review the guest went through, and the finished reflection.",
    steps: [
      {
        title: "Give the mirror a face",
        text: "Portraits chosen by the demo people. Where there is none, the mirror shows an honest monogram, never a made-up picture.",
        kind: "demo",
        href: "avatars",
        cta: "Open the avatar gallery",
      },
      {
        title: "Meet the cards",
        text: "Identity cards drawn from what each person confirmed and chose to publish.",
        kind: "demo",
        href: "cards",
        cta: "Open the card showcase",
      },
      {
        title: "Review what was found",
        text: "Confirm, edit or reject each discovery. See what the guest decided, in their own words.",
        kind: "demo",
        href: "reconcile#sources",
        cta: "See the review decisions",
      },
      {
        title: "A finished reflection",
        text: "The public page the guest chose to share.",
        kind: "demo",
        href: `people/${JUDGE_HANDLE}`,
        cta: "Open the guest's page",
      },
    ],
    notice: [
      "Copy that is warm and a little spooky, never frightening.",
      "A visible focus ring, keyboard operation and reduced-motion support.",
      "Every control works. A feature that does not exist has no button.",
    ],
  },
  {
    slug: "find-your-people",
    name: "Find Your People",
    lens: "Community",
    tagline: "Seventeen fictional people, found by who they are.",
    pitch:
      "Discovery starts from published identity. Each person shown has a reason in plain words, such as a shared statement or a shared interest. Then there are the Circles, public and private.",
    steps: [
      {
        title: "Discover",
        text: "Each person comes with the reason they appear, read from what both published. Everyone carries a Demo profile label.",
        kind: "demo",
        href: "discover",
        cta: "Open the discoveries",
      },
      {
        title: "Walk into a Circle",
        text: "Public Circles open to anyone. Private ones ask the owner. See who belongs to each.",
        kind: "demo",
        href: "discover#circles",
        cta: "See the Circles",
      },
      {
        title: "Visit a public page",
        text: "What a visitor sees. Private statements are absent.",
        kind: "demo",
        href: "people/mira_vale",
        cta: "Open Mira Vale's page",
      },
      {
        title: "See their cards",
        text: "How people chose to express themselves.",
        kind: "demo",
        href: "cards",
        cta: "Open the card showcase",
      },
    ],
    notice: [
      "No feed, no messaging and no follower counts.",
      "A person can block, decline or leave, and people who unpublish disappear from Discover.",
      "Everyone shown is fictional and labelled.",
    ],
  },
  {
    slug: "behind-the-mirror",
    name: "Behind the Mirror",
    lens: "Kiro engineering",
    tagline: "What was built with Kiro, and what was only set up.",
    pitch:
      "This path is deliberately plain. It separates what we observed working from what is merely present in the repository, using the project's own record.",
    steps: [
      {
        title: "The engine at work",
        text: "The reconciliation, replayed from the seeded synthetic replies with the same deterministic engine the product runs.",
        kind: "demo",
        href: "reconcile#groups",
        cta: "Open the replay",
      },
      {
        title: "The honest record",
        text: "One table of capabilities: verified, configured, not used.",
        kind: "repo",
        href: "docs/kiro-usage/README.md",
        cta: "Read the record",
      },
      {
        title: "Specifications",
        text: "Thirteen specs, each with requirements, design and tasks, written before the code.",
        kind: "repo",
        href: ".kiro/specs/",
        cta: "Browse the specs",
      },
      {
        title: "Steering",
        text: "Rules that shaped the code, for example the privacy rules behind the allowlist serializers.",
        kind: "repo",
        href: ".kiro/steering/privacy.md",
        cta: "Read the privacy steering",
      },
      {
        title: "The project MCP server",
        text: "A read-only server that lists specs and tasks and checks public routes.",
        kind: "repo",
        href: "tools/untold-mcp/server.py",
        cta: "Read the server",
      },
      {
        title: "Property-based tests",
        text: "Hypothesis properties for the parser, reconciliation, identity and more.",
        kind: "repo",
        href: "tests/property/",
        cta: "Browse the properties",
      },
      {
        title: "Hooks and agents",
        text: "Present in the repository. Their runs were not recorded.",
        kind: "repo",
        href: ".kiro/hooks/",
        cta: "See the hooks",
      },
    ],
    notice: [
      "The Kiro record lists what was verified. We do not claim more.",
      "Unticked spec tasks are listed in the release report, not hidden.",
      "The tests found real bugs. The record lists them.",
    ],
    capabilitiesTitle: "Used, configured, not used",
    capabilities: [
      {
        name: "Spec-driven development",
        status: "Verified",
        note: "Specs written before code, with tasks ticked when tests passed.",
      },
      {
        name: "Steering",
        status: "Verified",
        note: "Four files loaded in every session and visible in the code they shaped.",
      },
      {
        name: "Project MCP server",
        status: "Verified",
        note: "Called in the final session. The settings file is committed.",
      },
      {
        name: "Property-based testing",
        status: "Verified",
        note: "Hypothesis, in the normal test run.",
      },
      {
        name: "Hooks",
        status: "Configured",
        note: "Three hooks exist. No run was recorded.",
      },
      {
        name: "Custom agents",
        status: "Configured",
        note: "Four agent files exist. No run was recorded.",
      },
      { name: "Kiro Powers", status: "Not used", note: "None installed." },
    ],
  },
  {
    slug: "simplicity-by-design",
    name: "Simplicity by Design",
    lens: "Product architecture",
    tagline: "A hard idea, in as few screens as it takes.",
    pitch:
      "Identity reconciliation, privacy and a social graph are hard to explain. The product tries to hide none of it and show none of it more than once. Four steps carry the whole journey: summon, reflect, share and, whenever you like, leave.",
    steps: [
      {
        title: "Summon",
        text: "Copy a prompt, paste the answer. There are no accounts to connect. These are the two answers the guest pasted.",
        kind: "demo",
        href: "reconcile#sources",
        cta: "See the two sources",
      },
      {
        title: "Reflect",
        text: "Where assistants agree, where one noticed, and where they differ, in plain words.",
        kind: "demo",
        href: "reconcile#agreement",
        cta: "Open the comparison",
      },
      {
        title: "Share only what you choose",
        text: "What a visitor sees on a public page. Mira Vale also wrote a private note, and it is not there.",
        kind: "demo",
        href: "people/mira_vale",
        cta: "See what a visitor sees",
      },
      {
        title: "Find people",
        text: "A reason you can read for every person who appears.",
        kind: "demo",
        href: "discover",
        cta: "Open the discoveries",
      },
    ],
    notice: [
      "Seven top-level screens in the navigation, and no settings maze.",
      "Every statement shows its visibility with words, not only an icon.",
      "Private by default. Publishing names what becomes visible.",
    ],
  },
  {
    slug: "under-the-hood",
    name: "Under the Hood",
    lens: "Technical implementation",
    tagline: "Real services, a real database and real privacy checks.",
    pitch:
      "This is a running system, not a mock-up. A Next.js app, a FastAPI service, Supabase for sign-in, storage and Postgres, and a hosted image model for artwork only. The guest's published page is a real output of that system, and the avatar studio calls a real image model whenever the server has a key.",
    steps: [
      {
        title: "The public API's answer",
        text: "A published profile, fetched live from the API when you open the page, with the list of fields the API sent.",
        kind: "demo",
        href: `people/${JUDGE_HANDLE}#payload`,
        cta: "Open the guest's page",
      },
      {
        title: "Portraits, served safely",
        text: "Published avatars are streamed by the API. The private draft storage is never exposed.",
        kind: "demo",
        href: "avatars",
        cta: "Open the avatar gallery",
      },
      {
        title: "The architecture",
        text: "A modular monolith: one API, one web app, one database.",
        kind: "repo",
        href: "docs/architecture/overview.md",
        cta: "Read the overview",
      },
      {
        title: "The privacy proof",
        text: "Tests that a private statement never appears in public output.",
        kind: "repo",
        href: "tests/integration/test_public_profiles.py",
        cta: "Read the test",
      },
      {
        title: "Where the image model is called",
        text: "Only one module, only for artwork, only with fields the user approved.",
        kind: "repo",
        href: "services/api/app/imagegen/service.py",
        cta: "Read the image service",
      },
      {
        title: "The social graph",
        text: "Follows, connections and Circles are database functions with row-level security.",
        kind: "repo",
        href: "database/migrations/0013_social.sql",
        cta: "Read the migration",
      },
      {
        title: "Deletion",
        text: "Delete the account and the public page becomes a 404. Storage objects go too.",
        kind: "repo",
        href: "services/api/app/account/service.py",
        cta: "Read the service",
      },
    ],
    notice: [
      "The reconciliation engine is a pure function with property tests.",
      "The image model never writes identity text. Cards are rendered deterministically.",
      "Local tests use a fake image provider and say so. Production avatars use a real provider key.",
    ],
    capabilitiesTitle: "The stack",
    capabilities: [
      { name: "Next.js, React, Tailwind", status: "Real", note: "The web app you are using." },
      {
        name: "FastAPI, Python 3.12",
        status: "Real",
        note: "All business logic and authorization.",
      },
      {
        name: "Supabase",
        status: "Real",
        note: "Sign-in, Postgres with row-level security, storage.",
      },
      { name: "Image generation", status: "Real", note: "Artwork only, called from the API." },
      {
        name: "Fake image provider",
        status: "Local only",
        note: "Used by automated tests, never in production.",
      },
    ],
  },
];

export function findPath(slug: string): JudgePath | undefined {
  return judgePaths.find((p) => p.slug === slug);
}
