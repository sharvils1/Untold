import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { cardFixture } from "@/components/studio/fixtures";
import { exportName, exportPng, exportSvg } from "./export";

const content = cardFixture().content;

const readBlob = (b: Blob) =>
  new Promise<string>((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => resolve(String(r.result));
    r.onerror = () => reject(r.error);
    r.readAsText(b);
  });

describe("exportName", () => {
  it("makes a safe, stable file name from the title", () => {
    expect(exportName("Folklore & Maps", "portrait", "png")).toBe(
      "untold-folklore-maps-portrait.png",
    );
    expect(exportName("../../etc/passwd", "square", "svg")).toBe("untold-etc-passwd-square.svg");
    expect(exportName("???", "story", "png")).toBe("untold-card-story.png");
    expect(exportName("x".repeat(200), "story", "png").length).toBeLessThan(70);
    expect(exportName("Fo\u0000lk", "story", "png")).not.toContain("\u0000");
  });
});

describe("downloads", () => {
  const clicks: { href: string; download: string }[] = [];
  let blobs: Blob[] = [];

  beforeEach(() => {
    clicks.length = 0;
    blobs = [];
    vi.stubGlobal("URL", {
      createObjectURL: (b: Blob) => {
        blobs.push(b);
        return `blob:test/${blobs.length}`;
      },
      revokeObjectURL: vi.fn(),
    });
    vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(function (
      this: HTMLAnchorElement,
    ) {
      clicks.push({ href: this.href, download: this.download });
    });
  });
  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllGlobals();
  });

  it("saves the renderer's SVG with an explicit size", async () => {
    const name = exportSvg(content, "square");
    expect(name).toBe("untold-folklore-maps-square.svg");
    expect(clicks).toEqual([{ href: "blob:test/1", download: name }]);
    const text = await readBlob(blobs[0]!);
    expect(text).toMatch(/<svg[^>]* width="1080" height="1080"/);
    expect(text).toContain("Folklore");
  });

  it("rasterizes the same SVG into a PNG at the format size, with no network", async () => {
    const drawn: number[][] = [];
    class FakeImage {
      width = 0;
      height = 0;
      onload: (() => void) | null = null;
      onerror: (() => void) | null = null;
      set src(_: string) {
        queueMicrotask(() => this.onload?.());
      }
    }
    vi.stubGlobal("Image", FakeImage);
    vi.stubGlobal("fetch", () => {
      throw new Error("no network allowed");
    });
    const canvas = {
      width: 0,
      height: 0,
      getContext: () => ({ drawImage: (_i: unknown, ...a: number[]) => drawn.push(a) }),
      toBlob: (cb: (b: Blob | null) => void) => cb(new Blob(["png"], { type: "image/png" })),
    };
    const real = document.createElement.bind(document);
    vi.spyOn(document, "createElement").mockImplementation((tag: string) =>
      tag === "canvas" ? (canvas as unknown as HTMLCanvasElement) : real(tag),
    );
    const name = await exportPng(content, "story");
    expect(name).toBe("untold-folklore-maps-story.png");
    expect(drawn).toEqual([[0, 0, 1080, 1920]]);
    expect([canvas.width, canvas.height]).toEqual([1080, 1920]);
    expect(clicks[0]?.download).toBe(name);
    expect(blobs.some((b) => b.type === "image/svg+xml;charset=utf-8")).toBe(true);
  });

  it("reports an honest error when the card cannot be drawn or the canvas gives nothing", async () => {
    class BadImage {
      onerror: (() => void) | null = null;
      set src(_: string) {
        queueMicrotask(() => this.onerror?.());
      }
    }
    vi.stubGlobal("Image", BadImage);
    await expect(exportPng(content, "portrait")).rejects.toThrow("could not be drawn");
    expect(clicks).toEqual([]);
  });
});
