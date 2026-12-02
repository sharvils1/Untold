/**
 * The judge guide: six paths through the one real product. Data only. The pages render it.
 *
 * Rules for editing this file:
 * - Every `app` and `public` step points at a screen that already exists. A test checks `repo`
 *   paths exist in the repository.
 * - Claims about Kiro must match docs/kiro-usage/README.md ("Verified", "Configured", "Not used").
 * - Nobody here is a real person. The paths are inspired by what judging looks for, and say so.
 */

export const REPO_URL = "https://github.com/sharvils1/Untold";
export const repoLink = (path: string) =>
  path.endsWith("/") ? `${REPO_URL}/tree/main/${path}` : `${REPO_URL}/blob/main/${path}`;

export const JUDGE_HANDLE = "mirror_guest";

export type StepKind = "app" | "public" | "repo";

export interface JudgeStep {
  title: string;
  text: string;
  kind: StepKind;
  /** App route, public route, or repository path (no leading slash) for `repo`. */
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
    "A demo guest account is ready, already walked through the whole journey. Its sign-in details come with the submission notes. You can also create your own account.",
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
      title: "The paths are not people.",
      text: "They are inspired by what judging looks for. They do not represent any judge.",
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
        text: "Two submissions, one from ChatGPT and one from Claude, both labelled synthetic. Each statement shows its evidence and how it was proposed.",
        kind: "app",
        href: "/app/review",
        cta: "Open the discoveries",
      },
      {
        title: "See agreement, variation and contradiction",
        text: "Reconcile groups the statements. Look for the Planner against Improviser contradiction, the two different Hand-drawn maps, and the observations only one source made.",
        kind: "app",
        href: "/app/reconcile",
        cta: "Open the comparison",
      },
      {
        title: "Read the identity the guest decided on",
        text: "Contradictions are resolved by a person, in their own words. Open any statement to see which sources support it and how it changed.",
        kind: "app",
        href: "/app/identity",
        cta: "Open the identity",
      },
      {
        title: "Change something yourself",
        text: "Edit a statement, reject one, or add your own. The identity is yours to change, and every change is kept in its history.",
        kind: "app",
        href: "/app/identity/versions",
        cta: "See the versions",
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
      "The Haunted Mirror is a launch theme, not a gimmick. It lives in design tokens and copy. Look at what happens when there is nothing to show yet: the empty states are written, not left blank.",
    steps: [
      {
        title: "Start at the mirror",
        text: "The landing page, the arched mirror frame and the seven-step journey.",
        kind: "public",
        href: "/",
        cta: "Open the mirror",
      },
      {
        title: "Meet the onboarding",
        text: "Your name, a line about you and a few interests. Nothing else is asked.",
        kind: "app",
        href: "/app/onboarding",
        cta: "Open onboarding",
      },
      {
        title: "Review what was found",
        text: "Confirm, edit or reject each discovery. Each one shows who proposed it.",
        kind: "app",
        href: "/app/review",
        cta: "Review discoveries",
      },
      {
        title: "Give the mirror a face",
        text: "Pick an archetype, a palette, a motif and a mood. The mirror shows exactly what will be sent before anything is.",
        kind: "app",
        href: "/app/studio/avatars",
        cta: "Open the avatar studio",
      },
      {
        title: "Meet your cards",
        text: "Identity cards drawn from what you confirmed.",
        kind: "app",
        href: "/app/studio",
        cta: "Open the studio",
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
      "Discovery starts from published identity. Each person shown has a reason in plain words, such as a shared statement or a shared interest. Follow someone, ask to connect, or join a Circle.",
    steps: [
      {
        title: "Discover",
        text: "Each person comes with the reason they appear. Fictional people carry a Demo profile label.",
        kind: "app",
        href: "/app/discover",
        cta: "Open Discover",
      },
      {
        title: "Answer the requests",
        text: "The guest has pending connection requests and notifications waiting.",
        kind: "app",
        href: "/app/people",
        cta: "Open People",
      },
      {
        title: "Walk into a Circle",
        text: "Public Circles open to anyone. Private ones ask the owner. The guest owns one with requests to answer.",
        kind: "app",
        href: "/app/circles",
        cta: "Open Circles",
      },
      {
        title: "Visit a public page",
        text: "What a visitor sees without signing in. Private statements are absent.",
        kind: "public",
        href: "/u/mira_vale",
        cta: "Open Mira Vale's page",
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
        text: "Copy a prompt, paste the answer. There are no accounts to connect.",
        kind: "app",
        href: "/app/summon",
        cta: "Open Summon",
      },
      {
        title: "Reflect",
        text: "Where assistants agree, where one noticed, and where they differ, in plain words.",
        kind: "app",
        href: "/app/reconcile",
        cta: "Open the comparison",
      },
      {
        title: "Choose what to share",
        text: "Preview exactly what visitors will see, then confirm. Nothing is public by accident.",
        kind: "app",
        href: "/app/publish",
        cta: "Open Publish",
      },
      {
        title: "Leave whenever you like",
        text: "Delete the account and everything with it, including images.",
        kind: "app",
        href: "/app/account",
        cta: "Open Account",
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
        title: "The architecture",
        text: "A modular monolith: one API, one web app, one database.",
        kind: "repo",
        href: "docs/architecture/overview.md",
        cta: "Read the overview",
      },
      {
        title: "A real public page",
        text: "Built by an allowlist serializer. Private statements and evidence cannot appear.",
        kind: "public",
        href: "/u/mirror_guest",
        cta: "Open the guest's page",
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
