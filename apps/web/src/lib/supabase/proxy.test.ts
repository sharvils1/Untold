// @vitest-environment node
import { NextRequest } from "next/server";
import { beforeEach, describe, expect, it, vi } from "vitest";

const claims = vi.hoisted(() => ({ value: null as null | { sub: string }, throws: false }));
vi.mock("@supabase/ssr", () => ({
  createServerClient: () => ({
    auth: {
      getClaims: async () => {
        if (claims.throws) throw new Error("network");
        return { data: claims.value ? { claims: claims.value } : null, error: null };
      },
    },
  }),
}));

import { guardRequest } from "./proxy";

const env = {
  NEXT_PUBLIC_SUPABASE_URL: "http://127.0.0.1:54421",
  NEXT_PUBLIC_SUPABASE_ANON_KEY: "anon",
  NEXT_PUBLIC_API_BASE_URL: "http://localhost:8000",
};
const req = (path: string) => new NextRequest(`http://localhost:3000${path}`);

beforeEach(() => {
  Object.entries(env).forEach(([k, v]) => vi.stubEnv(k, v));
  claims.value = null;
  claims.throws = false;
});

describe("guardRequest (Supabase client mocked: tests routing only, not Supabase)", () => {
  it.each(["/app", "/app/onboarding", "/app/summon/claude"])(
    "redirects signed-out %s to sign-in with next",
    async (path) => {
      const r = await guardRequest(req(`${path}?a=1`));
      expect(r.status).toBe(307);
      const location = new URL(r.headers.get("location")!);
      expect(location.pathname).toBe("/sign-in");
      expect(location.searchParams.get("next")).toBe(`${path}?a=1`);
    },
  );

  it("lets a signed-in user through to /app", async () => {
    claims.value = { sub: "u1" };
    const r = await guardRequest(req("/app/summon"));
    expect(r.headers.get("location")).toBeNull();
  });

  it("sends signed-in users away from the auth pages", async () => {
    claims.value = { sub: "u1" };
    for (const p of ["/sign-in", "/sign-up"]) {
      expect(new URL((await guardRequest(req(p))).headers.get("location")!).pathname).toBe("/app");
    }
  });

  it("shows the auth pages to signed-out visitors and ignores public pages", async () => {
    expect((await guardRequest(req("/sign-in"))).headers.get("location")).toBeNull();
    expect((await guardRequest(req("/"))).headers.get("location")).toBeNull();
  });

  it("fails closed when claim verification errors", async () => {
    claims.throws = true;
    const r = await guardRequest(req("/app"));
    expect(new URL(r.headers.get("location")!).pathname).toBe("/sign-in");
  });

  it("fails closed when the deployment is not configured", async () => {
    vi.stubEnv("NEXT_PUBLIC_SUPABASE_URL", "");
    const r = await guardRequest(req("/app"));
    expect(new URL(r.headers.get("location")!).pathname).toBe("/sign-in");
  });
});
