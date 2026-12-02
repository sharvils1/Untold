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
export const GENDER_PRESENTATIONS = [
  "masculine",
  "feminine",
  "androgynous",
  "no_preference",
  "custom",
] as const;
export const APPARENT_AGES = ["teen", "20s", "30s", "40s", "50plus", "no_preference"] as const;
export const APPEARANCE_NOTE_MAX = 80;
export const MODES = ["archetype", "abstract", "photo"] as const;
export { MOTIFS, PALETTES };
