import { beforeEach, describe, expect, it, vi } from "vitest";

// A plain function, not vi.fn: vitest's spies surface rejected results as unhandled rejections.
const fake = vi.hoisted(() => ({
  impl: (async () => undefined) as (...a: unknown[]) => Promise<unknown>,
  calls: [] as unknown[][],
}));
vi.mock("@/lib/api/client", () => {
  class ApiError extends Error {
    constructor(
      readonly code: string,
      message: string,
      readonly status: number,
      readonly details?: { path: (string | number)[] | string; message: string }[],
    ) {
      super(message);
    }
  }
  return {
    ApiError,
    api: {
      importResponse: (...a: unknown[]) => {
        fake.calls.push(a);
        return fake.impl(...a);
      },
    },
  };
});

import { ApiError } from "@/lib/api/client";
import { importResponseAction } from "./actions";

beforeEach(() => {
  fake.calls = [];
});
const failWith = (make: () => Error) =>
  (fake.impl = async () => {
    throw make();
  });

describe("importResponseAction (API faked)", () => {
  it("maps a successful import to plain data", async () => {
    fake.impl = async () => ({
      status: "imported",
      chunk_index: 2,
      extraction: {
        extraction_id: "e",
        provider: "claude",
        total: 2,
        received: [2],
        missing: [1],
        complete: false,
      },
      discoveries_added: 3,
      warnings: [],
    });
    const r = await importResponseAction("claude", "text");
    expect(fake.calls).toEqual([["claude", "text"]]);
    expect(r).toMatchObject({ ok: true, chunkIndex: 2, discoveriesAdded: 3 });
  });

  it.each([
    ["JSON pointer (import errors)", "/attributes/0/confidence", "/attributes/0/confidence"],
    ["array (request validation)", ["body", "text"], "/body/text"],
  ])("accepts validation details as a %s", async (_name, path, expected) => {
    failWith(() => new ApiError("invalid_document", "bad", 422, [{ path, message: "m" }]));
    expect(await importResponseAction("claude", "t")).toMatchObject({
      ok: false,
      details: [{ path: expected, message: "m" }],
    });
  });

  it.each([
    ["signed-out", () => new ApiError("unauthenticated", "x", 401), "unauthenticated"],
    ["unavailable", () => new ApiError("api_unreachable", "x", 0), "unavailable"],
    ["unexpected", () => new Error("boom: secret internals"), "error"],
  ])("maps %s failures to a plain result", async (_name, make, code) => {
    failWith(make);
    const r = await importResponseAction("claude", "t");
    expect(r).toMatchObject({ ok: false, code });
    expect(JSON.stringify(r)).not.toContain("secret internals");
  });
});
