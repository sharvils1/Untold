import type { Palette } from "./types";

export interface PaletteColors {
  bg1: string;
  bg2: string;
  accent: string;
  glow: string;
  text: string;
  muted: string;
}

/** Presentation tokens of the renderer. Text colours all keep at least 4.5:1 on bg1. */
export const PALETTE_COLORS: Record<Palette, PaletteColors> = {
  ember: {
    bg1: "#1c0f0c",
    bg2: "#5a2410",
    accent: "#f0a35a",
    glow: "#e0702a",
    text: "#f8efe4",
    muted: "#d8bfa8",
  },
  moonlit: {
    bg1: "#0b1226",
    bg2: "#2a3a6e",
    accent: "#b9c7f5",
    glow: "#7c93e0",
    text: "#f1f4ff",
    muted: "#b8c2e6",
  },
  verdigris: {
    bg1: "#07191a",
    bg2: "#14585a",
    accent: "#7fd6c8",
    glow: "#2fa598",
    text: "#eefaf7",
    muted: "#a9d3cc",
  },
  violet: {
    bg1: "#150c2b",
    bg2: "#4b2a8a",
    accent: "#c9a8ff",
    glow: "#8f78d6",
    text: "#f6f0ff",
    muted: "#c7b8e8",
  },
  bone: {
    bg1: "#17140f",
    bg2: "#4d4535",
    accent: "#e6d8b0",
    glow: "#c9a45c",
    text: "#f7f1e3",
    muted: "#cfc4a8",
  },
  tide: {
    bg1: "#071a24",
    bg2: "#115170",
    accent: "#8bd0f0",
    glow: "#3a9ccc",
    text: "#eef8fd",
    muted: "#a4cde0",
  },
  rust: {
    bg1: "#1d0e0a",
    bg2: "#6b2a17",
    accent: "#f2915f",
    glow: "#c4532a",
    text: "#fbefe8",
    muted: "#dcb8a6",
  },
  ink: {
    bg1: "#07080f",
    bg2: "#262a48",
    accent: "#c9a45c",
    glow: "#6b6fb0",
    text: "#f3eee2",
    muted: "#b9b6cf",
  },
};
