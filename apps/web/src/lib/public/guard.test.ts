import { NextRequest } from "next/server";
import { afterEach, describe, expect, it, vi } from "vitest";
import { guardPublicPage } from "./guard";

vi.stubEnv("NEXT_PUBLIC_SUPABASE_URL", "https://x.supabase.test");
vi.stubEnv("NEXT_PUBLIC_SUPABASE_ANON_KEY", "anon");
vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "https://api.test");
afterEach(() => vi.restoreAllMocks());
const req = (path: string) => new NextRequest(`http://localhost${path}`);

describe("guardPublicPage", () => {
  it("answers a real 404 when the API says not found", async () => {
    const spy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(new Response("{}", { status: 404 }));
    const r = await guardPublicPage(req("/u/Ghost"));
    expect(r?.status).toBe(404);
    expect(r?.headers.get("cache-control")).toBe("no-store");
    const [url, init] = spy.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("https://api.test/api/public/profiles/ghost");
    expect(init.headers).toBeUndefined(); // no credentials
  });
  it("lets a published profile and an unreachable API through to the page", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(new Response("{}", { status: 200 }));
    expect(await guardPublicPage(req("/u/ghost"))).toBeNull();
    vi.spyOn(globalThis, "fetch").mockRejectedValueOnce(new Error("down"));
    expect(await guardPublicPage(req("/u/ghost"))).toBeNull();
  });
  it("ignores other paths, including the avatar", async () => {
    const spy = vi.spyOn(globalThis, "fetch");
    expect(await guardPublicPage(req("/u/ghost/avatar"))).toBeNull();
    expect(await guardPublicPage(req("/app"))).toBeNull();
    expect(spy).not.toHaveBeenCalled();
  });
});
