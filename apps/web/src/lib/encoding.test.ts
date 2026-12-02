import { readdirSync, readFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { describe, expect, it } from "vitest";

function files(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((e) =>
    e.isDirectory()
      ? files(join(dir, e.name))
      : /\.(ts|tsx|css)$/.test(e.name)
        ? [join(dir, e.name)]
        : [],
  );
}

describe("source encoding", () => {
  it("has no U+FFFD replacement character in any web source file", () => {
    const bad = files(resolve(__dirname, "..")).filter((f) =>
      readFileSync(f, "utf8").includes("\uFFFD"),
    );
    expect(bad).toEqual([]);
  });
});
