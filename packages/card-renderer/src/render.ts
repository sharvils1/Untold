import { PALETTE_COLORS } from "./palettes";
import { motifSvg } from "./motifs";
import { fnv1a, mulberry32, n2, truncate, wrapText, xmlEscape } from "./text";
import {
  FORMATS,
  type CardClaim,
  type CardContent,
  type CardFormat,
  type RenderOptions,
} from "./types";

const SERIF = "Georgia, 'Times New Roman', serif";
const SANS = "'Segoe UI', Arial, sans-serif";
/** Average glyph width as a fraction of the font size. Conservative so text never overflows. */
const GLYPH = 0.56;

export const KIND_TAG: Record<CardClaim["kind"], string> = {
  stated: "YOUR WORDS",
  observed: "OBSERVED",
  inferred: "INFERRED",
};

interface Layout {
  w: number;
  h: number;
  m: number; // outer margin
  artH: number;
  titleLines: number;
  descLines: number;
}

function layoutFor(format: CardFormat): Layout {
  const { width: w, height: h } = FORMATS[format];
  const m = Math.round(w * 0.05);
  const artShare = format === "portrait" ? 0.38 : format === "square" ? 0.34 : 0.34;
  return {
    w,
    h,
    m,
    artH: Math.round(h * artShare),
    titleLines: format === "square" ? 2 : 2,
    descLines: format === "story" ? 5 : format === "portrait" ? 4 : 3,
  };
}

/** Text alternative: the title and every claim with its kind. */
export function describeCard(content: CardContent, audience: "owner" | "public" = "owner"): string {
  const claims = content.claims
    .map((c) => `${truncate(c.label, 80)} (${c.kind}): ${truncate(c.value, 400)}`)
    .join("; ");
  return `${audience === "public" ? "Identity card" : "Private identity card"}. ${truncate(content.title, 60)}. ${claims}.`;
}

function textLines(
  lines: string[],
  x: number,
  y0: number,
  size: number,
  lead: number,
  attrs: string,
  anchor: "start" | "middle" | "end",
): string {
  return lines
    .map(
      (l, i) =>
        `<text x="${n2(x)}" y="${n2(y0 + i * lead)}" font-size="${n2(size)}" text-anchor="${anchor}" ${attrs}>${xmlEscape(l)}</text>`,
    )
    .join("");
}

function artPanel(content: CardContent, L: Layout, p: string): string {
  const { art } = content;
  const c = PALETTE_COLORS[art.palette];
  const x = L.m * 2;
  const y = L.m * 2;
  const w = L.w - L.m * 4;
  const h = L.artH;
  const rand = mulberry32(parseInt(art.seed.slice(0, 8), 16) || 1);
  let dust = "";
  for (let i = 0; i < 42; i++) {
    const dx = x + rand() * w;
    const dy = y + rand() * h;
    const r = 0.8 + rand() * 2.2;
    const o = 0.15 + rand() * 0.6;
    dust += `<circle cx="${n2(dx)}" cy="${n2(dy)}" r="${n2(r)}" fill="${c.accent}" opacity="${n2(o)}"/>`;
  }
  const size = Math.min(w, h) * 0.62;
  const cx = x + w / 2;
  const cy = y + h / 2;
  return (
    `<g clip-path="url(#${p}-clip)">` +
    `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="url(#${p}-bg)"/>` +
    `<circle cx="${n2(cx)}" cy="${n2(cy)}" r="${n2(size * 0.8)}" fill="url(#${p}-glow)"/>` +
    dust +
    motifSvg(art.motif, cx, cy, size, c.accent) +
    `</g>` +
    `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${n2(L.m * 0.4)}" fill="none" stroke="${c.accent}" stroke-opacity="0.55" stroke-width="2"/>`
  );
}

function claimsBlock(
  content: CardContent,
  L: Layout,
  y0: number,
  yEnd: number,
): { svg: string; shown: number } {
  const c = PALETTE_COLORS[content.art.palette];
  const comp = content.art.composition;
  const fs = Math.round(L.w * 0.034);
  const small = Math.round(L.w * 0.022);
  const left = L.m * 2 + (comp === "framed" ? L.m * 0.8 : 0);
  const right = L.w - L.m * 2 - (comp === "framed" ? L.m * 0.8 : 0);
  const avail = right - left;
  const rowH = comp === "centered" ? fs * 2.5 : comp === "framed" ? fs * 3.0 : fs * 2.9;
  const claims = content.claims;
  let fit = Math.max(0, Math.floor((yEnd - y0) / rowH));
  let shown = Math.min(claims.length, fit);
  const hidden = claims.length - shown;
  if (hidden > 0 && shown > 0) shown -= 1; // room for "+N more"
  const labelChars = Math.floor((avail - fs * 6) / (fs * GLYPH));
  const valueChars = Math.floor((avail - small * 2) / (small * GLYPH));
  let out = "";
  for (let i = 0; i < shown; i++) {
    const claim = claims[i] as CardClaim;
    const y = y0 + i * rowH;
    const inferred = claim.kind === "inferred";
    const marker = inferred
      ? `stroke="${c.accent}" stroke-width="2" fill="none" stroke-dasharray="3 2"`
      : `fill="${c.accent}"`;
    const diamond = (cx: number, cy: number, r: number) =>
      `<path d="M ${n2(cx)} ${n2(cy - r)} L ${n2(cx + r)} ${n2(cy)} L ${n2(cx)} ${n2(cy + r)} L ${n2(cx - r)} ${n2(cy)} Z" ${marker}/>`;
    const tag = KIND_TAG[claim.kind];
    if (comp === "centered") {
      const mid = L.w / 2;
      out +=
        textLines(
          [truncate(claim.label, Math.floor(avail / (fs * GLYPH)))],
          mid,
          y + fs,
          fs,
          0,
          `font-family="${SERIF}" font-weight="700" fill="${c.text}"`,
          "middle",
        ) +
        diamond(mid, y + fs * 1.55, small * 0.45) +
        textLines(
          [tag],
          mid + small,
          y + fs * 1.85,
          small * 0.9,
          0,
          `font-family="${SANS}" letter-spacing="1.5" fill="${c.muted}"`,
          "start",
        );
    } else {
      if (comp === "ledger") {
        out += `<path d="M ${left} ${n2(y - fs * 0.3)} L ${right} ${n2(y - fs * 0.3)}" stroke="${c.accent}" stroke-opacity="0.35" stroke-width="1"/>`;
      }
      out +=
        diamond(left + small * 0.6, y + fs * 0.55, small * 0.55) +
        textLines(
          [truncate(claim.label, labelChars)],
          left + small * 1.8,
          y + fs,
          fs,
          0,
          `font-family="${SERIF}" font-weight="700" fill="${c.text}"`,
          "start",
        ) +
        textLines(
          [tag],
          right,
          y + fs,
          small * 0.9,
          0,
          `font-family="${SANS}" letter-spacing="1.5" fill="${c.muted}"`,
          "end",
        ) +
        textLines(
          [truncate(claim.value, valueChars)],
          left + small * 1.8,
          y + fs * 1.85,
          small,
          0,
          `font-family="${SERIF}" ${inferred ? 'font-style="italic" ' : ""}fill="${c.muted}"`,
          "start",
        );
    }
  }
  if (hidden > 0) {
    const y = y0 + shown * rowH + fs * 0.9;
    const more = `+${claims.length - shown} more`;
    out += textLines(
      [more],
      comp === "centered" ? L.w / 2 : left,
      y,
      small,
      0,
      `font-family="${SANS}" letter-spacing="1" fill="${c.muted}"`,
      comp === "centered" ? "middle" : "start",
    );
  }
  if (comp === "framed") {
    const top = y0 - fs * 0.9;
    const h = Math.max(fs, Math.min(yEnd, y0 + (shown + (hidden > 0 ? 1 : 0)) * rowH) - top);
    out =
      `<rect x="${n2(L.m * 2)}" y="${n2(top)}" width="${n2(L.w - L.m * 4)}" height="${n2(h)}" rx="${n2(L.m * 0.4)}" fill="#000000" fill-opacity="0.22" stroke="${c.accent}" stroke-opacity="0.5" stroke-width="1.5"/>` +
      out;
  }
  fit = shown;
  return { svg: out, shown: fit };
}

/** Render a card to an SVG string. Pure: same content and format give the same bytes. */
export function renderCardSvg(content: CardContent, options: RenderOptions = {}): string {
  const format = options.format ?? "portrait";
  const L = layoutFor(format);
  const c = PALETTE_COLORS[content.art.palette];
  const p = `u${fnv1a(`${format}|${JSON.stringify(content)}`).toString(16)}`;
  const centered = content.art.composition === "centered";
  const anchor = centered ? "middle" : "start";
  const tx = centered ? L.w / 2 : L.m * 2;
  const textW = L.w - L.m * 4;

  const titleSize = Math.round(L.w * 0.062);
  const titleChars = Math.floor(textW / (titleSize * GLYPH));
  const titleLines = wrapText(content.title, titleChars, L.titleLines);
  let y = L.m * 2 + L.artH + L.m * 1.4 + titleSize * 0.8;
  const title = textLines(
    titleLines,
    tx,
    y,
    titleSize,
    titleSize * 1.15,
    `font-family="${SERIF}" font-weight="700" fill="${c.text}"`,
    anchor,
  );
  y += (titleLines.length - 1) * titleSize * 1.15 + L.m * 0.9;

  const descSize = Math.round(L.w * 0.03);
  const descChars = Math.floor(textW / (descSize * GLYPH));
  const descLines = wrapText(content.description, descChars, L.descLines);
  const desc = textLines(
    descLines,
    tx,
    y + descSize,
    descSize,
    descSize * 1.4,
    `font-family="${SERIF}" font-style="italic" fill="${c.muted}"`,
    anchor,
  );
  y += descLines.length * descSize * 1.4 + L.m * 1.1;

  const footerY = L.h - L.m * 2.1;
  const claims = claimsBlock(content, L, y + descSize * 0.4, footerY - L.m * 0.8);
  const footer = `<text x="${n2(L.w / 2)}" y="${n2(footerY + L.m * 0.55)}" font-size="${n2(L.w * 0.02)}" text-anchor="middle" font-family="${SANS}" letter-spacing="6" fill="${c.accent}">${xmlEscape(options.footer ?? "UNTOLD")}</text>`;

  const size = options.sized ? ` width="${L.w}" height="${L.h}"` : "";
  const description = xmlEscape(describeCard(content, options.audience));
  const artX = L.m * 2;
  return (
    `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${L.w} ${L.h}"${size} role="img" aria-labelledby="${p}-t ${p}-d" preserveAspectRatio="xMidYMid meet">` +
    `<title id="${p}-t">${xmlEscape(content.title)}</title>` +
    `<desc id="${p}-d">${description}</desc>` +
    `<defs>` +
    `<linearGradient id="${p}-bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${c.bg2}"/><stop offset="1" stop-color="${c.bg1}"/></linearGradient>` +
    `<linearGradient id="${p}-card" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${c.bg2}" stop-opacity="0.55"/><stop offset="0.55" stop-color="${c.bg1}"/><stop offset="1" stop-color="${c.bg1}"/></linearGradient>` +
    `<radialGradient id="${p}-glow"><stop offset="0" stop-color="${c.glow}" stop-opacity="0.55"/><stop offset="1" stop-color="${c.glow}" stop-opacity="0"/></radialGradient>` +
    `<clipPath id="${p}-clip"><rect x="${artX}" y="${artX}" width="${L.w - L.m * 4}" height="${L.artH}" rx="${n2(L.m * 0.4)}"/></clipPath>` +
    `</defs>` +
    `<rect width="${L.w}" height="${L.h}" fill="url(#${p}-card)"/>` +
    `<rect x="${L.m}" y="${L.m}" width="${L.w - L.m * 2}" height="${L.h - L.m * 2}" rx="${n2(L.m * 0.7)}" fill="none" stroke="${c.accent}" stroke-width="3"/>` +
    `<rect x="${n2(L.m * 1.3)}" y="${n2(L.m * 1.3)}" width="${n2(L.w - L.m * 2.6)}" height="${n2(L.h - L.m * 2.6)}" rx="${n2(L.m * 0.5)}" fill="none" stroke="${c.accent}" stroke-opacity="0.4" stroke-width="1"/>` +
    artPanel(content, L, p) +
    `<g aria-hidden="true">${title}${desc}${claims.svg}${footer}</g>` +
    `</svg>`
  );
}
