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
  { href: "/design", label: "Design reference" },
] as const;

export const hero = {
  eyebrow: "The Haunted Mirror",
  title: "Step in front of the mirror.",
  lead: "Your AI assistants have been quietly learning who you are. Bring what they know into the light, correct what they got wrong, and keep what feels true.",
  cta: "See how the mirror works",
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
