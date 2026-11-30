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
  { href: "/sign-in", label: "Sign in" },
] as const;

export const navSignedIn = [
  { href: "/", label: "The mirror" },
  { href: "/app", label: "Your reflection" },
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
  next: "When the assistant answers, keep that answer. Bringing it back to the mirror is the next chapter of the journey and is not available yet.",
} as const;
