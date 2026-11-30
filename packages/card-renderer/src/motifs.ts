import { n2 } from "./text";
import type { Motif } from "./types";

/** Line drawings centred on (cx, cy) in a box of about `s` units. Pure geometry, no randomness. */
export function motifSvg(motif: Motif, cx: number, cy: number, s: number, accent: string): string {
  const k = s / 100;
  const p = (x: number, y: number) => `${n2(cx + x * k)} ${n2(cy + y * k)}`;
  const stroke = `fill="none" stroke="${accent}" stroke-width="${n2(2.4 * k)}" stroke-linecap="round" stroke-linejoin="round"`;
  switch (motif) {
    case "moon":
      return `<path d="M ${p(18, -46)} A ${n2(46 * k)} ${n2(46 * k)} 0 1 0 ${p(18, 46)} A ${n2(34 * k)} ${n2(34 * k)} 0 1 1 ${p(18, -46)} Z" ${stroke}/>`;
    case "keyhole":
      return (
        `<circle cx="${n2(cx)}" cy="${n2(cy - 14 * k)}" r="${n2(22 * k)}" ${stroke}/>` +
        `<path d="M ${p(-12, 6)} L ${p(-24, 46)} L ${p(24, 46)} L ${p(12, 6)}" ${stroke}/>`
      );
    case "candle":
      return (
        `<rect x="${n2(cx - 14 * k)}" y="${n2(cy - 8 * k)}" width="${n2(28 * k)}" height="${n2(56 * k)}" rx="${n2(3 * k)}" ${stroke}/>` +
        `<path d="M ${p(0, -46)} C ${p(14, -28)} ${p(12, -14)} ${p(0, -10)} C ${p(-12, -14)} ${p(-14, -28)} ${p(0, -46)} Z" ${stroke}/>` +
        `<path d="M ${p(-26, 48)} L ${p(26, 48)}" ${stroke}/>`
      );
    case "mirror":
      return (
        `<ellipse cx="${n2(cx)}" cy="${n2(cy - 8 * k)}" rx="${n2(30 * k)}" ry="${n2(40 * k)}" ${stroke}/>` +
        `<path d="M ${p(0, 32)} L ${p(0, 50)} M ${p(-14, 50)} L ${p(14, 50)}" ${stroke}/>` +
        `<path d="M ${p(-14, -26)} Q ${p(-20, -10)} ${p(-14, 6)}" ${stroke}/>`
      );
    case "thread":
      return (
        `<path d="M ${p(-50, 10)} C ${p(-30, -40)} ${p(-10, 50)} ${p(10, -10)} S ${p(40, -30)} ${p(50, 20)}" ${stroke}/>` +
        `<circle cx="${n2(cx - 50 * k)}" cy="${n2(cy + 10 * k)}" r="${n2(5 * k)}" ${stroke}/>` +
        `<circle cx="${n2(cx + 50 * k)}" cy="${n2(cy + 20 * k)}" r="${n2(5 * k)}" ${stroke}/>`
      );
    case "lantern":
      return (
        `<path d="M ${p(-16, -34)} L ${p(16, -34)} L ${p(24, -20)} L ${p(24, 30)} L ${p(-24, 30)} L ${p(-24, -20)} Z" ${stroke}/>` +
        `<path d="M ${p(-10, -34)} C ${p(-10, -52)} ${p(10, -52)} ${p(10, -34)}" ${stroke}/>` +
        `<circle cx="${n2(cx)}" cy="${n2(cy + 4 * k)}" r="${n2(9 * k)}" ${stroke}/>` +
        `<path d="M ${p(-28, 44)} L ${p(28, 44)}" ${stroke}/>`
      );
    case "door":
      return (
        `<path d="M ${p(-30, 48)} L ${p(-30, -10)} A ${n2(30 * k)} ${n2(34 * k)} 0 0 1 ${p(30, -10)} L ${p(30, 48)} Z" ${stroke}/>` +
        `<path d="M ${p(0, -42)} L ${p(0, 48)}" ${stroke}/>` +
        `<circle cx="${n2(cx + 12 * k)}" cy="${n2(cy + 14 * k)}" r="${n2(3.5 * k)}" ${stroke}/>`
      );
    case "compass":
      return (
        `<circle cx="${n2(cx)}" cy="${n2(cy)}" r="${n2(44 * k)}" ${stroke}/>` +
        `<path d="M ${p(0, -38)} L ${p(8, -8)} L ${p(38, 0)} L ${p(8, 8)} L ${p(0, 38)} L ${p(-8, 8)} L ${p(-38, 0)} L ${p(-8, -8)} Z" ${stroke}/>`
      );
  }
}
