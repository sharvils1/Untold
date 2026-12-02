/**
 * Launch-theme copy (Haunted Mirror). Kept out of components so a later theme
 * replaces this file and the tokens, not the markup.
 */
export const brand = {
  name: "UNTOLD",
  tagline: "Discover yourself. Express yourself. Find your people.",
} as const;

export const nav = [
  { href: "/", label: "The mirror" },
  { href: "/#journey", label: "The journey" },
  { href: "/judges", label: "For judges" },
  { href: "/sign-in", label: "Sign in" },
] as const;

export const navSignedIn = [
  { href: "/app", label: "Your reflection" },
  { href: "/app/identity", label: "Identity" },
  { href: "/app/studio", label: "Studio" },
  { href: "/app/publish", label: "Publish" },
  { href: "/app/discover", label: "Discover" },
  { href: "/app/circles", label: "Circles" },
  { href: "/app/people", label: "People" },
] as const;

export const hero = {
  eyebrow: "The Haunted Mirror",
  title: "Step in front of the mirror.",
  lead: "Your AI assistants have been quietly learning who you are. Bring what they know into the light, correct what they got wrong, and keep what feels true.",
  cta: "Enter the mirror",
  ctaSignedIn: "Return to your reflection",
  secondaryCta: "See how the mirror works",
  mirrorCaption: "Nothing is reflected yet. Your reflection begins when you do.",
} as const;

export const journey = {
  eyebrow: "The journey",
  title: "Seven steps from a whisper to a card.",
  lead: "Every step is yours to take, skip or undo. The mirror proposes. You decide.",
  steps: [
    { name: "Approach", text: "Meet the mirror and decide what you want to see." },
    {
      name: "Summon",
      text: "Copy a prompt, ask your AI assistants, and bring their answers back.",
    },
    {
      name: "Reflect",
      text: "See where your assistants agree, where they differ, and where they disagree.",
    },
    { name: "Reveal", text: "Review each proposed trait with the evidence behind it." },
    { name: "Claim", text: "Confirm, edit or reject. Nothing counts until you say so." },
    { name: "Express", text: "Turn what you kept into an identity card." },
    { name: "Share", text: "Choose exactly which parts become public." },
  ],
} as const;

export const promises = {
  title: "Three promises",
  items: [
    {
      title: "You decide",
      text: "AI proposes. Every trait stays a proposal until you confirm, edit or reject it.",
    },
    {
      title: "Private by default",
      text: "Nothing is visible to anyone else until you publish it, field by field.",
    },
    {
      title: "Backed by evidence",
      text: "Each trait shows where it came from, and that evidence stays yours alone.",
    },
  ],
} as const;

export const cardPreview = {
  eyebrow: "Your identity card",
  title: "Built from what you keep.",
  lead: "Text, stats and layout are drawn from the traits you confirmed. Artwork is optional and chosen by you.",
  emptyTitle: "No card yet",
  emptyText: "Your card appears here once you have reviewed your reflection.",
} as const;

export const authCopy = {
  "sign-in": {
    title: "Welcome back to the mirror",
    lead: "Sign in to continue where you left off.",
    submit: "Sign in",
    pending: "Opening the mirror",
    switchPrompt: "New here?",
    switchAction: "Create an account",
  },
  "sign-up": {
    title: "Begin your reflection",
    lead: "An email and a password are all the mirror needs. Everything you add later stays private until you say otherwise.",
    submit: "Create account",
    pending: "Creating your account",
    switchPrompt: "Already have an account?",
    switchAction: "Sign in",
  },
  confirmation: {
    title: "Check your email",
    text: "Open the link inside to confirm your address, then sign in.",
  },
} as const;

export const onboarding = {
  eyebrow: "Approach the mirror",
  steps: [
    {
      key: "name",
      label: "Name",
      title: "What shall the mirror call you?",
      lead: "A name or nickname is enough. It appears only to you until you choose to publish something.",
    },
    {
      key: "intro",
      label: "Words",
      title: "Say a few words about yourself.",
      lead: "Optional. One line, in your own voice. The mirror will not treat it as proof of anything.",
    },
    {
      key: "interests",
      label: "Interests",
      title: "What draws your attention?",
      lead: "Pick up to 12 to give the mirror somewhere to begin. You can change them any time.",
    },
    {
      key: "review",
      label: "Review",
      title: "This is what the mirror holds so far.",
      lead: "Check it over. Nothing here is public, and you can edit it later.",
    },
  ],
} as const;

export const summon = {
  eyebrow: "Summon",
  title: "Whom shall the mirror ask?",
  lead: "Choose the assistant that knows you best. You will copy a prompt into it yourself. UNTOLD never connects to your accounts.",
  promptEyebrow: "Your prompt",
  promptLead:
    "Copy this into a new conversation with the assistant. It asks only for what the assistant can really see, and for honest gaps instead of guesses.",
  next: "When the assistant answers, copy its whole reply and bring it back to the mirror.",
  importCta: "I have the answer",
} as const;

export const importCopy = {
  eyebrow: "Reflect",
  title: "Bring the answer back",
  lead: "Paste the assistant's reply. The mirror reads it, checks it against the format, and shows you what it found. Nothing is added to your identity until you decide.",
  steps: [
    "Run the prompt in your assistant and wait for its reply.",
    "Copy the whole reply, including any code block.",
    "Paste it below. If the assistant sent several parts, paste them one at a time, in any order.",
  ],
  pasteLabel: "The assistant's reply",
  pasteHint: "Up to 100,000 characters. Pasted text is read and checked, never published.",
  submit: "Read the reply",
  pending: "Reading the reply",
  incompleteTitle: "More parts to come",
  alreadyTitle: "You already pasted this part",
  alreadyText: "Nothing was added a second time.",
} as const;

export const reviewCopy = {
  eyebrow: "Reveal",
  lead: "These are proposals, not facts. Confirm what is true, edit what is close, reject what is wrong. Everything stays private.",
  sections: {
    explicit: {
      title: "Stated",
      lead: "Backed by your own words or things the assistant plainly saw.",
    },
    mixed: {
      title: "Stated and inferred",
      lead: "Part of the evidence is stated, and part is the assistant's own conclusion.",
    },
    inferred: {
      title: "Inferred",
      lead: "The assistant's own conclusions. Treat them as guesses until you confirm them.",
    },
    conflicts: {
      title: "Conflicting statements",
      lead: "Two parts of the same response disagree about the same thing. Both are shown with their evidence. Confirm one, edit, or reject both.",
    },
    unknowns: {
      title: "Unknown or missing",
      lead: "What the assistant said it could not determine. It is kept as unknown, not guessed.",
      none: "The assistant did not list anything it could not determine.",
    },
  },
  empty: {
    title: "Nothing to review in this reply",
    text: "The assistant did not report anything it could support. That is a valid answer.",
  },
} as const;

export const reconcileCopy = {
  eyebrow: "Compare",
  title: "Where your assistants agree and differ",
  lead: "The mirror lines up what each assistant said. It does not pick winners and it does not fill gaps. Your decisions are saved here and publish nothing.",
  sections: {
    contradiction: {
      title: "Conflicts",
      lead: "These statements cannot both be true. Choose one, keep several, write your own, or leave it for later.",
    },
    variation: {
      title: "Described differently",
      lead: "The assistants describe this in different ways that do not rule each other out. Keep one, or keep them together.",
    },
    agreement: {
      title: "Agreement",
      lead: "More than one source says the same thing. Agreement is a stronger hint, not proof.",
    },
    unique: {
      title: "Mentioned by one source",
      lead: "Only one source said this. Others staying quiet is not disagreement.",
    },
  },
  empty: {
    title: "Nothing to compare yet",
    text: "Bring back a reply from an assistant first. The mirror will not invent anything to compare.",
  },
  singleSource: {
    title: "One source so far",
    text: "Agreement needs a second perspective. Bring back a reply from another assistant to see where they meet.",
  },
} as const;

export const identityCopy = {
  eyebrow: "Your identity",
  title: "What you have kept",
  lead: "Only what you chose to keep lives here. Nothing arrives on its own, everything starts private, and you can change or remove any of it.",
  empty: {
    title: "Nothing kept yet",
    text: "Compare what your assistants said, decide what is true, then add it here. You can also write something yourself.",
  },
  sections: {
    promoted: {
      title: "From your assistants",
      lead: "Statements you confirmed after comparing what your assistants said.",
    },
    authored: { title: "Written by you", lead: "Statements in your own words." },
  },
  support: {
    authored: "Written by you",
    supported: "Backed by an assistant's reply",
    source_rejected: "A source was rejected by you",
    source_deleted: "Its source was deleted",
  },
  supportHelp: {
    source_rejected:
      "You rejected a discovery this came from. The statement stays because you confirmed it, but it is not shown publicly until the source is restored.",
    source_deleted:
      "The import it came from was deleted, so its evidence is gone. The statement stays because you confirmed it, but it cannot be made public.",
  },
  visibility: {
    private: "Private",
    connections: "Connections",
    public: "Public",
  },
  publicNote:
    "Public here means eligible. Nothing is shown to anyone else yet. You will choose what to publish later.",
} as const;

export const studioCopy = {
  eyebrow: "Expression Studio",
  title: "Your reflections, made into cards",
  lead: "Each card is built only from what you confirmed in your identity. The mirror arranges your own words. It adds nothing about you, and nothing here is shared.",
  private: "Private. Only you can see this.",
  insufficient: {
    title: "The mirror needs more of you",
    text: "Cards are made from the statements you have kept in your identity. Keep at least two, then come back.",
    compare: "Compare your assistants",
    write: "Write your own",
  },
  none: {
    title: "No cards yet",
    text: "Your identity is ready. Ask the mirror to arrange what you kept into cards. This reads your identity and changes nothing in it.",
  },
  generate: "Conjure cards",
  generateMore: "Conjure more cards",
  nothingNew: "Nothing new to make from your identity right now.",
  made: (n: number) => (n === 1 ? "One card made." : `${n} cards made.`),
  outdated: "Out of date",
  outdatedHelp:
    "Something this card is built from was changed or removed after it was made. The card still shows what it showed. Regenerate it to bring it up to date.",
  kinds: {
    stated: "In your words",
    observed: "Observed by an assistant, confirmed by you",
    inferred: "Inferred by an assistant, confirmed by you",
  },
  kindShort: { stated: "Your words", observed: "Observed", inferred: "Inferred" },
  written: "Written by you",
  engine: "Arranged from your claims",
  claimState: {
    current: "Matches your identity",
    changed: "Changed in your identity since",
    removed: "Removed from your identity",
  },
  formats: { portrait: "Portrait", square: "Square", story: "Story" },
  limit: "You have as many cards as the studio can hold. Delete one to make room.",
} as const;
