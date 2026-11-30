import { describe, expect, it, vi } from "vitest";
import type { SupabaseClient } from "@supabase/supabase-js";
import { ConfigurationError, readPublicConfig } from "@/lib/config";
import { createSupabaseAdapter } from "./supabase-adapter";
import { safeNextPath } from "./types";

function client(auth: Record<string, unknown>) {
  return { auth } as unknown as SupabaseClient;
}

describe("safeNextPath", () => {
  it.each([
    ["/app", "/app"],
    ["/app/onboarding", "/app/onboarding"],
    ["/app?x=1", "/app?x=1"],
    ["//evil.example", "/app"],
    ["https://evil.example", "/app"],
    ["/\\evil.example", "/app"],
    ["/sign-in", "/app"],
    ["/application", "/app"],
    ["/app/\nx", "/app"],
    ["", "/app"],
    [null, "/app"],
    [undefined, "/app"],
  ])("%s -> %s", (input, expected) => {
    expect(safeNextPath(input)).toBe(expected);
  });
});

describe("readPublicConfig", () => {
  const good = {
    NEXT_PUBLIC_SUPABASE_URL: "http://127.0.0.1:54421",
    NEXT_PUBLIC_SUPABASE_ANON_KEY: "anon",
    NEXT_PUBLIC_API_BASE_URL: "http://localhost:8000/",
  };
  it("returns validated public values and trims trailing slashes", () => {
    expect(readPublicConfig(good).apiBaseUrl).toBe("http://localhost:8000");
  });
  it("names every missing variable and never a value", () => {
    try {
      readPublicConfig({
        NEXT_PUBLIC_SUPABASE_URL: "not a url",
        NEXT_PUBLIC_SUPABASE_ANON_KEY: "",
      });
      throw new Error("should have thrown");
    } catch (e) {
      expect(e).toBeInstanceOf(ConfigurationError);
      const { message, missing } = e as ConfigurationError;
      expect(missing).toEqual([
        "NEXT_PUBLIC_SUPABASE_URL",
        "NEXT_PUBLIC_SUPABASE_ANON_KEY",
        "NEXT_PUBLIC_API_BASE_URL",
      ]);
      expect(message).not.toContain("not a url");
    }
  });
  it("never reads a service-role variable", () => {
    expect(Object.keys(readPublicConfig(good))).toEqual([
      "supabaseUrl",
      "supabaseAnonKey",
      "apiBaseUrl",
    ]);
  });
});

describe("Supabase adapter", () => {
  it("signs up and reports a signed-in session", async () => {
    const signUp = vi.fn().mockResolvedValue({ data: { session: {} }, error: null });
    const adapter = createSupabaseAdapter(client({ signUp }));
    expect(await adapter.signUp("a@b.co", "password1")).toEqual({ status: "signed_in" });
    expect(signUp).toHaveBeenCalledWith({ email: "a@b.co", password: "password1" });
  });
  it("reports confirmation required when no session is returned", async () => {
    const signUp = vi.fn().mockResolvedValue({ data: { session: null, user: {} }, error: null });
    expect(await createSupabaseAdapter(client({ signUp })).signUp("a@b.co", "password1")).toEqual({
      status: "confirmation_required",
    });
  });
  it("does not reveal whether an address is registered", async () => {
    const signUp = vi
      .fn()
      .mockResolvedValue({ data: {}, error: { code: "user_already_exists", status: 422 } });
    const r = await createSupabaseAdapter(client({ signUp })).signUp("a@b.co", "password1");
    expect(r.status).toBe("error");
    expect(JSON.stringify(r)).not.toMatch(/already (registered|exists)/i);
  });
  it("maps bad credentials, rate limits and network failures to plain messages", async () => {
    const make = (result: unknown) =>
      createSupabaseAdapter(client({ signInWithPassword: vi.fn().mockResolvedValue(result) }));
    expect(
      await make({
        data: {},
        error: { code: "invalid_credentials", status: 400 },
      }).signInWithPassword("a@b.co", "x"),
    ).toEqual({ status: "error", message: "That email and password do not match." });
    const limited = await make({ data: {}, error: { status: 429 } }).signInWithPassword(
      "a@b.co",
      "x",
    );
    expect(limited).toMatchObject({ status: "error", message: expect.stringMatching(/too many/i) });
    const down = createSupabaseAdapter(
      client({ signInWithPassword: vi.fn().mockRejectedValue(new TypeError("fetch failed")) }),
    );
    expect(await down.signInWithPassword("a@b.co", "x")).toMatchObject({
      status: "error",
      message: expect.stringMatching(/could not reach/i),
    });
  });
  it("signs out and surfaces failure", async () => {
    const ok = createSupabaseAdapter(
      client({ signOut: vi.fn().mockResolvedValue({ error: null }) }),
    );
    expect(await ok.signOut()).toEqual({ status: "signed_out" });
    const bad = createSupabaseAdapter(
      client({ signOut: vi.fn().mockResolvedValue({ error: { status: 500 } }) }),
    );
    expect((await bad.signOut()).status).toBe("error");
  });
});
