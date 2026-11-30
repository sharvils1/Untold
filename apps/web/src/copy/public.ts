export const publicCopy = {
  eyebrow: "A reflection, in their own words",
  since: (when: string) => `On the mirror since ${when}`,
  interests: "Interests",
  attributes: "What they say about themselves",
  cards: "Expression cards",
  cta: {
    title: "Everyone has an untold side.",
    body: "Ask your own assistants what they have noticed, keep what feels true, and share only what you choose.",
    action: "Find your reflection",
  },
  notFound: {
    title: "No reflection here",
    body: "This page does not exist, or its owner has taken it down.",
  },
  unavailable: {
    title: "The mirror is clouded",
    body: "This page could not be loaded right now. Try again in a moment.",
  },
  description: (handle: string) => `@${handle} on UNTOLD, a public identity shared on purpose.`,
} as const;

export const publishCopy = {
  eyebrow: "Share your reflection",
  title: "Publish a public page",
  lead: "Nothing is public until you say so. Choose what a visitor will see, read the preview, and confirm. You can take the page down at any time and it disappears on the next visit.",
  handle: {
    legend: "Your public address",
    help: "3 to 24 characters: lowercase letters, digits and underscores. It cannot change while your page is published.",
    save: "Claim this handle",
    lockedHelp: "Unpublish your page to change the handle.",
  },
  fields: {
    legend: "About you",
    name: "Show my display name",
    intro: "Show my introduction",
    interests: "Show my interests",
  },
  attributes: {
    legend: "Identity statements",
    body: "Only statements you have already marked public are shown. Publishing never changes that.",
    link: "Choose which statements are public",
  },
  cards: {
    legend: "Cards",
    none: "You have no cards yet.",
    max: (n: number) => `Choose up to ${n}.`,
  },
  avatar: {
    legend: "Portrait",
    none: "No portrait",
    help: "Selecting a portrait in the studio does not publish it. Choose here.",
  },
  preview: "Preview what visitors will see",
  confirm: "I have read the preview. Publish exactly this.",
  publish: "Publish",
  update: "Update my public page",
  unpublish: "Unpublish now",
} as const;
