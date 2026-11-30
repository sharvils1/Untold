import { MOTIFS, PALETTES } from "@untold/card-renderer";

/** The closed choices for an avatar. A contract test keeps these equal to the API's lists. */
export const ARCHETYPES = [
  "wanderer",
  "keeper",
  "alchemist",
  "cartographer",
  "storyteller",
  "guardian",
  "trickster",
  "seer",
  "maker",
  "sage",
  "dreamer",
  "lantern-bearer",
] as const;
export const MOODS = ["calm", "fierce", "wistful", "playful", "solemn", "luminous"] as const;
export const MODES = ["archetype", "abstract", "photo"] as const;
export { MOTIFS, PALETTES };
