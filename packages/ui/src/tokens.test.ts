import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const srcDir = join(__dirname);
const css = readFileSync(join(srcDir, "styles", "tokens.css"), "utf8");

function token(name: string): string {
  const match = new RegExp(`--${name}:\\s*(#[0-9a-fA-F]{6})\\s*;`).exec(css);
  if (!match?.[1]) throw new Error(`token --${name} missing or not a 6-digit hex`);
  return match[1];
}

function luminance(hex: string): number {
  const channels = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * channels[0]! + 0.7152 * channels[1]! + 0.0722 * channels[2]!;
}

function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x) as [number, number];
  return (hi + 0.05) / (lo + 0.05);
}

const backgrounds = ["bg", "bg-deep", "surface", "surface-raised"];

describe("design tokens: WCAG AA", () => {
  const textOnBackgrounds: Array<[string, number]> = [
    ["text", 4.5],
    ["muted", 4.5],
    ["accent", 4.5],
    ["accent-2", 4.5],
    ["danger", 4.5],
  ];
  for (const fg of textOnBackgrounds) {
    for (const bg of backgrounds) {
      it(`--${fg[0]} on --${bg} is at least ${fg[1]}:1`, () => {
        expect(contrast(token(fg[0]), token(bg))).toBeGreaterThanOrEqual(fg[1]);
      });
    }
  }

  it("--on-accent on --accent and --accent-strong is at least 4.5:1", () => {
    expect(contrast(token("on-accent"), token("accent"))).toBeGreaterThanOrEqual(4.5);
    expect(contrast(token("on-accent"), token("accent-strong"))).toBeGreaterThanOrEqual(4.5);
  });

  it("--accent-strong text on --surface-raised (nav hover) is at least 4.5:1", () => {
    expect(contrast(token("accent-strong"), token("surface-raised"))).toBeGreaterThanOrEqual(4.5);
  });

  it("--border-strong (control outline) is at least 3:1 against --bg", () => {
    expect(contrast(token("border-strong"), token("bg"))).toBeGreaterThanOrEqual(3);
  });
});

describe("design tokens: single source", () => {
  function sourceFiles(dir: string): string[] {
    return readdirSync(dir).flatMap((name) => {
      const path = join(dir, name);
      if (statSync(path).isDirectory()) return name === "styles" ? [] : sourceFiles(path);
      return /\.(tsx?|css)$/.test(name) && !name.includes(".test.") ? [path] : [];
    });
  }

  it("components contain no hard-coded colours", () => {
    const offenders = sourceFiles(srcDir).filter((file) =>
      /#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(/.test(readFileSync(file, "utf8")),
    );
    expect(offenders).toEqual([]);
  });
});
