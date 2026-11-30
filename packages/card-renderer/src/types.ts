/** Card content as the API stores it (spec 06 design, format 1). */
export const PALETTES = [
  "ember",
  "moonlit",
  "verdigris",
  "violet",
  "bone",
  "tide",
  "rust",
  "ink",
] as const;
export const MOTIFS = [
  "moon",
  "keyhole",
  "candle",
  "mirror",
  "thread",
  "lantern",
  "door",
  "compass",
] as const;
export const COMPOSITIONS = ["centered", "framed", "ledger"] as const;
export const CLAIM_KINDS = ["stated", "observed", "inferred"] as const;

export type Palette = (typeof PALETTES)[number];
export type Motif = (typeof MOTIFS)[number];
export type Composition = (typeof COMPOSITIONS)[number];
export type ClaimKind = (typeof CLAIM_KINDS)[number];
export type CardFormat = "portrait" | "square" | "story";

export interface CardClaim {
  attribute_id: string;
  category: string;
  label: string;
  value: string;
  kind: ClaimKind;
  basis: string;
  confidence: string | null;
}

export interface CardArt {
  palette: Palette;
  motif: Motif;
  composition: Composition;
  seed: string;
  source: "engine" | "user" | "ai";
  rationale: string;
}

export interface CardContent {
  format: 1;
  lens: string;
  variant: number;
  title: string;
  title_source: "engine" | "user" | "ai";
  description: string;
  description_source: "engine" | "user" | "ai";
  claims: CardClaim[];
  art: CardArt;
}

export interface RenderOptions {
  format?: CardFormat;
  /** Add width and height (needed to rasterize). Omit for a responsive, container-sized SVG. */
  sized?: boolean;
  /** Who the card is for. Only changes the text alternative: a public card is not called private. */
  audience?: "owner" | "public";
  /** Footer wordmark. */
  footer?: string;
}

export const FORMATS: Record<CardFormat, { width: number; height: number }> = {
  portrait: { width: 900, height: 1260 },
  square: { width: 1080, height: 1080 },
  story: { width: 1080, height: 1920 },
};
