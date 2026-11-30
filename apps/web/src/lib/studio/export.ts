import { FORMATS, renderCardSvg, type CardContent, type CardFormat } from "@untold/card-renderer";

/** A file name safe on every platform, from the card title. */
export function exportName(title: string, format: CardFormat, ext: "svg" | "png"): string {
  const slug = title
    .normalize("NFKD")
    .replace(/[^\p{L}\p{N}]+/gu, "-")
    .replace(/^-+|-+$/g, "")
    .toLowerCase()
    .slice(0, 40);
  return `untold-${slug || "card"}-${format}.${ext}`;
}

function save(blob: Blob, name: string) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function exportSvg(content: CardContent, format: CardFormat): string {
  const name = exportName(content.title, format, "svg");
  const svg = renderCardSvg(content, { format, sized: true });
  save(new Blob([svg], { type: "image/svg+xml;charset=utf-8" }), name);
  return name;
}

/** Rasterize the same SVG in the browser. No server and no network. */
export async function exportPng(content: CardContent, format: CardFormat): Promise<string> {
  const { width, height } = FORMATS[format];
  const svg = renderCardSvg(content, { format, sized: true });
  const url = URL.createObjectURL(new Blob([svg], { type: "image/svg+xml;charset=utf-8" }));
  try {
    const image = new Image();
    image.width = width;
    image.height = height;
    await new Promise<void>((resolve, reject) => {
      image.onload = () => resolve();
      image.onerror = () => reject(new Error("The card could not be drawn."));
      image.src = url;
    });
    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext("2d");
    if (!ctx) throw new Error("This browser cannot draw the card.");
    ctx.drawImage(image, 0, 0, width, height);
    const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/png"));
    if (!blob) throw new Error("The image could not be made.");
    const name = exportName(content.title, format, "png");
    save(blob, name);
    return name;
  } finally {
    URL.revokeObjectURL(url);
  }
}
