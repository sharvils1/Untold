import { describe, expect, it } from "vitest";
import { basisLabel, confidenceLabel, describePath, statusLabel } from "./format";

describe("describePath", () => {
  it.each([
    ["", "The response"],
    ["/attributes/2/confidence", "Discovery 3, confidence"],
    ["/attributes/0/evidence/1/provider", "Discovery 1, evidence, item 2, provider"],
    ["/attributes", "The discoveries list"],
    ["/source/chunk/index", "source, chunk, index"],
    ["/source/extraction_id", "source, extraction id"],
  ])("%s", (path, text) => expect(describePath(path)).toBe(text));
});

describe("labels", () => {
  it("never calls an inference a fact", () => {
    expect(basisLabel.inferred).toBe("Inferred");
    expect(basisLabel.mixed).toBe("Stated and inferred");
    expect(statusLabel("proposed", "Claude")).toBe("Proposed by Claude");
    expect(statusLabel("confirmed", "Claude")).toBe("Confirmed by you");
  });
  it("formats confidence as a percentage", () => expect(confidenceLabel(0.456)).toBe("46%"));
});
