/** Pure text helpers: XML-safe output and character-budget wrapping (no DOM measuring). */

const ELLIPSIS = "\u2026";
// XML 1.0 forbids most control characters and lone surrogates.
const FORBIDDEN =
  // eslint-disable-next-line no-control-regex
  /[\u0000-\u0008\u000B\u000C\u000E-\u001F\uFFFE\uFFFF]|[\uD800-\uDBFF](?![\uDC00-\uDFFF])|(?<![\uD800-\uDBFF])[\uDC00-\uDFFF]/g;

export function clean(text: string): string {
  return text.replace(FORBIDDEN, "").replace(/[\t\r\n]+/g, " ");
}

export function xmlEscape(text: string): string {
  return clean(text)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function clip(chars: string[], max: number): string {
  if (chars.length <= max) return chars.join("");
  return (
    chars
      .slice(0, Math.max(0, max - 1))
      .join("")
      .trimEnd() + ELLIPSIS
  );
}

/** One line, cut with an ellipsis at `max` characters (code points). */
export function truncate(text: string, max: number): string {
  return clip(Array.from(clean(text)), Math.max(1, max));
}

/**
 * Greedy wrap by character budget. At most `maxLines` lines of at most `maxChars` characters
 * each; text that does not fit ends in an ellipsis. Same input, same output, on server and client.
 */
export function wrapText(text: string, maxChars: number, maxLines: number): string[] {
  const width = Math.max(1, Math.floor(maxChars));
  const words = clean(text).split(/ +/).filter(Boolean);
  const lines: string[] = [];
  let line = "";
  const push = (l: string) => lines.push(l);
  for (const word of words) {
    let rest = Array.from(word);
    while (rest.length > width) {
      if (line) {
        push(line);
        line = "";
      }
      push(rest.slice(0, width).join(""));
      rest = rest.slice(width);
    }
    const w = rest.join("");
    if (!line) line = w;
    else if (Array.from(line).length + 1 + rest.length <= width) line += " " + w;
    else {
      push(line);
      line = w;
    }
  }
  if (line) push(line);
  if (lines.length <= maxLines) return lines;
  const kept = lines.slice(0, maxLines);
  const last = Array.from(kept[maxLines - 1] ?? "");
  kept[maxLines - 1] =
    last.length >= width
      ? last
          .slice(0, width - 1)
          .join("")
          .trimEnd() + ELLIPSIS
      : last.join("") + ELLIPSIS;
  return kept;
}

/** Small deterministic hashes and PRNG. No Math.random, no Date. */
export function fnv1a(text: string): number {
  let h = 0x811c9dc5;
  for (let i = 0; i < text.length; i++) {
    h ^= text.charCodeAt(i);
    h = Math.imul(h, 0x01000193) >>> 0;
  }
  return h >>> 0;
}

export function mulberry32(seed: number): () => number {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export const n2 = (x: number): string => (Math.round(x * 100) / 100).toString();
