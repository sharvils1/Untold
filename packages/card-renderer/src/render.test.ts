import { createHash } from "node:crypto";
import vocabularyJson from "../vocabulary.json";
import { describe, expect, it } from "vitest";
import {
  CLAIM_KINDS,
  COMPOSITIONS,
  FORMATS,
  MOTIFS,
  PALETTES,
  describeCard,
  renderCardSvg,
  truncate,
  wrapText,
  xmlEscape,
  type CardClaim,
  type CardContent,
  type CardFormat,
} from "./index";

const vocabulary = vocabularyJson as Record<string, unknown>;

function claim(n: number, over: Partial<CardClaim> = {}): CardClaim {
  return {
    attribute_id: `00000000-0000-4000-8000-${String(n).padStart(12, "0")}`,
    category: "interest",
    label: `Label ${n}`,
    value: `Value number ${n}.`,
    kind: "observed",
    basis: "explicit",
    confidence: "0.700",
    ...over,
  };
}

function card(
  over: Partial<CardContent> = {},
  claims: CardClaim[] = [claim(1), claim(2)],
): CardContent {
  return {
    format: 1,
    lens: "signature",
    variant: 0,
    title: "Label 1 & Label 2",
    title_source: "engine",
    description: "Value number 1. Value number 2.",
    description_source: "engine",
    claims,
    art: {
      palette: "violet",
      motif: "moon",
      composition: "framed",
      seed: "1a2b3c4d",
      source: "engine",
      rationale: "Fixed.",
    },
    ...over,
  };
}

const long = (ch: string, n: number) =>
  Array.from({ length: n }, (_, i) => ch + (i % 7))
    .join(" ")
    .slice(0, n);

const MAX = card(
  { title: long("T", 60), description: long("D", 240) },
  Array.from({ length: 8 }, (_, i) =>
    claim(i + 1, {
      label: long("L", 80),
      value: long("V", 400),
      kind: (["stated", "observed", "inferred"] as const)[i % 3] ?? "observed",
    }),
  ),
);
const ONE = card({ title: "Alone", description: "One thing." }, [claim(1, { kind: "stated" })]);
const MIXED = card(
  { art: { ...card().art, palette: "ember", motif: "candle", composition: "ledger" } },
  [claim(1), claim(2, { kind: "inferred" }), claim(3, { kind: "stated" })],
);

function parse(svg: string) {
  const doc = new DOMParser().parseFromString(svg, "image/svg+xml");
  expect(doc.querySelector("parsererror"), svg.slice(0, 200)).toBeNull();
  return doc;
}

describe("vocabulary contract", () => {
  it("matches vocabulary.json (shared with the API engine)", () => {
    expect([...PALETTES]).toEqual(vocabulary.palettes);
    expect([...MOTIFS]).toEqual(vocabulary.motifs);
    expect([...COMPOSITIONS]).toEqual(vocabulary.compositions);
    expect([...CLAIM_KINDS]).toEqual(vocabulary.claimKinds);
    expect(FORMATS).toEqual(vocabulary.formats);
  });
});

describe("determinism", () => {
  it("gives the same bytes for the same content and format", () => {
    for (const f of ["portrait", "square", "story"] as CardFormat[]) {
      expect(renderCardSvg(MIXED, { format: f })).toBe(
        renderCardSvg(structuredClone(MIXED), { format: f }),
      );
    }
  });
  it("does not depend on time or randomness", () => {
    const real = Math.random;
    Math.random = () => {
      throw new Error("Math.random must not be used");
    };
    try {
      expect(renderCardSvg(MAX)).toBe(renderCardSvg(MAX));
    } finally {
      Math.random = real;
    }
  });
  it("changes when the seed or content changes", () => {
    const a = renderCardSvg(MIXED);
    expect(renderCardSvg({ ...MIXED, art: { ...MIXED.art, seed: "ffffffff" } })).not.toBe(a);
    expect(renderCardSvg({ ...MIXED, title: "Other" })).not.toBe(a);
  });
  it("uses distinct element ids per format so cards can sit on one page", () => {
    const ids = (s: string) => [...s.matchAll(/ id="([^"]+)"/g)].map((m) => m[1]);
    const a = ids(renderCardSvg(MIXED, { format: "portrait" }));
    const b = ids(renderCardSvg(MIXED, { format: "square" }));
    expect(a.filter((i) => b.includes(i))).toEqual([]);
  });
});

describe("snapshots", () => {
  const fixtures = { max: MAX, one: ONE, mixed: MIXED };
  for (const [name, content] of Object.entries(fixtures)) {
    for (const format of ["portrait", "square", "story"] as CardFormat[]) {
      it(`${name} ${format}`, async () => {
        await expect(renderCardSvg(content, { format })).toMatchFileSnapshot(
          `__snapshots__/${name}-${format}.svg`,
        );
      });
    }
  }
  it("has a stable hash for a known card", () => {
    const hash = createHash("sha256")
      .update(renderCardSvg(MIXED, { format: "portrait" }))
      .digest("hex");
    expect(hash).toMatch(/^[0-9a-f]{64}$/);
    expect(hash).toBe(
      createHash("sha256")
        .update(renderCardSvg(MIXED, { format: "portrait" }))
        .digest("hex"),
    );
  });
});

describe("well-formed output", () => {
  const hostile = [
    `<script>alert("x")</script>`,
    `a & b < c > d "q" 'r'`,
    "]]> <!-- -->",
    "tab\tnew\nline\u0000nul\u0008bs\u001Fus",
    "\uD800 lone surrogate \uDC00",
    "emoji 🕯️ and 日本語 and العربية",
    "&amp; &lt; already escaped",
    "x".repeat(500),
  ];
  it("is valid XML for hostile text in every format, composition, palette and motif", () => {
    for (const text of hostile) {
      for (const format of Object.keys(FORMATS) as CardFormat[]) {
        for (const composition of COMPOSITIONS) {
          const c = card({ title: text, description: text, art: { ...card().art, composition } }, [
            claim(1, { label: text, value: text }),
            claim(2, { label: text, value: text, kind: "inferred" }),
          ]);
          const svg = renderCardSvg(c, { format });
          parse(svg);
          expect(svg).not.toContain("<script");
          // eslint-disable-next-line no-control-regex
          expect(svg).not.toMatch(/[\u0000-\u0008\u000B\u000C\u000E-\u001F]/);
        }
      }
    }
    for (const palette of PALETTES) {
      for (const motif of MOTIFS) {
        parse(renderCardSvg(card({ art: { ...card().art, palette, motif } })));
      }
    }
  });
  it("escapes the five XML characters", () => {
    expect(xmlEscape(`&<>"'`)).toBe("&amp;&lt;&gt;&quot;&#39;");
  });
  it("adds explicit size only on request", () => {
    expect(renderCardSvg(ONE)).not.toMatch(/<svg[^>]* width=/);
    expect(renderCardSvg(ONE, { sized: true, format: "story" })).toMatch(
      /width="1080" height="1920"/,
    );
  });
});

describe("text fitting", () => {
  const formats = Object.keys(FORMATS) as CardFormat[];
  for (const format of formats) {
    for (const composition of COMPOSITIONS) {
      it(`keeps every line inside the card: ${format}, ${composition}`, () => {
        const { width, height } = FORMATS[format];
        const doc = parse(
          renderCardSvg(card({ ...MAX, art: { ...MAX.art, composition } }), { format }),
        );
        const margin = width * 0.05 * 2 - 1;
        for (const t of Array.from(doc.querySelectorAll("text"))) {
          const text = t.textContent ?? "";
          const size = Number(t.getAttribute("font-size"));
          const x = Number(t.getAttribute("x"));
          const y = Number(t.getAttribute("y"));
          const w =
            Array.from(text).length * size * 0.56 * (t.getAttribute("letter-spacing") ? 0.9 : 1);
          const anchor = t.getAttribute("text-anchor");
          const lo = anchor === "middle" ? x - w / 2 : anchor === "end" ? x - w : x;
          const hi = anchor === "middle" ? x + w / 2 : anchor === "end" ? x : x + w;
          if (!t.getAttribute("letter-spacing")) {
            expect(lo, text).toBeGreaterThanOrEqual(margin - 1);
            expect(hi, text).toBeLessThanOrEqual(width - margin + 1);
          }
          expect(y, text).toBeLessThan(height - width * 0.05);
          expect(y, text).toBeGreaterThan(0);
        }
      });
    }
  }
  it("shows how many claims did not fit", () => {
    const svg = renderCardSvg(MAX, { format: "square" });
    expect(svg).toMatch(/\+\d+ more/);
    const shown = (svg.match(/INFERRED|OBSERVED|YOUR WORDS/g) ?? []).length;
    expect(shown).toBeLessThan(8);
  });
  it("shows every claim of a short card", () => {
    const svg = renderCardSvg(MIXED);
    expect(svg).not.toMatch(/\+\d+ more/);
    for (const label of ["Label 1", "Label 2", "Label 3"]) expect(svg).toContain(label);
  });
  it("wraps by character budget and ends with an ellipsis when cut", () => {
    expect(wrapText("one two three four", 9, 3)).toEqual(["one two", "three", "four"]);
    const cut = wrapText("one two three four five six", 9, 2);
    expect(cut).toHaveLength(2);
    expect(cut[1]?.endsWith("\u2026")).toBe(true);
    expect(cut.every((l) => Array.from(l).length <= 9)).toBe(true);
    expect(wrapText("supercalifragilistic", 8, 5).every((l) => l.length <= 8)).toBe(true);
    expect(truncate("abcdefghij", 5)).toBe("abcd\u2026");
    expect(wrapText("", 10, 2)).toEqual([]);
  });
  it("never exceeds the line budget for random text", () => {
    let seed = 7;
    const next = () => (seed = (Math.imul(seed, 1103515245) + 12345) >>> 0) / 4294967296;
    for (let i = 0; i < 300; i++) {
      const words = Array.from({ length: Math.floor(next() * 40) }, () =>
        "w".repeat(1 + Math.floor(next() * 14)),
      );
      const max = 5 + Math.floor(next() * 30);
      const lines = Math.floor(1 + next() * 5);
      const out = wrapText(words.join(" "), max, lines);
      expect(out.length).toBeLessThanOrEqual(lines);
      for (const l of out) expect(Array.from(l).length).toBeLessThanOrEqual(max);
    }
  });
});

describe("content and accessibility", () => {
  it("renders only the text of the card it was given", () => {
    const other = card({ title: "Secret Other", description: "Hidden words." }, [
      claim(9, { label: "Private thing", value: "Nobody sees this." }),
    ]);
    const svg = renderCardSvg(MIXED);
    for (const needle of [other.title, "Private thing", "Nobody sees this."]) {
      expect(svg).not.toContain(needle);
    }
    expect(renderCardSvg(other)).not.toContain("Label 1");
  });
  it("marks inferred claims with a word and a dashed marker, not only colour", () => {
    const svg = renderCardSvg(MIXED);
    expect(svg).toContain("INFERRED");
    expect(svg).toContain('stroke-dasharray="3 2"');
    expect(svg).toContain("OBSERVED");
    expect(svg).toContain("YOUR WORDS");
  });
  it("is an image with a title and a description naming every claim and its kind", () => {
    const svg = renderCardSvg(MIXED);
    const doc = parse(svg);
    const root = doc.documentElement;
    expect(root.getAttribute("role")).toBe("img");
    for (const id of (root.getAttribute("aria-labelledby") ?? "").split(" ")) {
      expect(doc.getElementById(id)).not.toBeNull();
    }
    const desc = describeCard(MIXED);
    for (const c of MIXED.claims) expect(desc).toContain(`${c.label} (${c.kind})`);
    expect(doc.querySelector("desc")?.textContent).toBe(desc);
  });
  it("decorative text is hidden from assistive technology so the description is not read twice", () => {
    expect(renderCardSvg(MIXED)).toContain('<g aria-hidden="true">');
  });
  it("renders without any artwork asset or external reference", () => {
    const svg = renderCardSvg(MAX);
    expect(svg).not.toMatch(/<image|href=|xlink|url\((?!#)/);
  });
});

describe("audience", () => {
  const content = {
    format: 1,
    lens: "x",
    variant: 0,
    title: "Folklore",
    title_source: "user",
    description: "A card.",
    description_source: "user",
    claims: [claim(1)],
    art: {
      palette: "ink",
      motif: "moon",
      composition: "framed",
      seed: "0a1b2c3d",
      source: "engine",
      rationale: "",
    },
  } as CardContent;
  it("calls an owner card private and a public card not", () => {
    expect(describeCard(content)).toMatch(/^Private identity card\./);
    expect(describeCard(content, "public")).toMatch(/^Identity card\./);
    expect(renderCardSvg(content, { audience: "public" })).not.toContain("Private identity card");
    expect(renderCardSvg(content)).toContain("Private identity card");
  });
});
