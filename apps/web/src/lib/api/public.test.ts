import { afterEach, describe, expect, it, vi } from "vitest";
import { getPublicAvatar, getPublicProfile } from "./public";
import { publicFixture } from "@/components/public/fixtures";

vi.stubEnv("NEXT_PUBLIC_SUPABASE_URL", "https://x.supabase.test");
vi.stubEnv("NEXT_PUBLIC_SUPABASE_ANON_KEY", "anon");
vi.stubEnv("NEXT_PUBLIC_API_BASE_URL", "https://api.test");

afterEach(() => vi.restoreAllMocks());

describe("public API client", () => {
  it("never sends credentials and never caches", async () => {
    const spy = vi
      .spyOn(globalThis, "fetch")
      .mockResolvedValue(new Response(JSON.stringify(publicFixture()), { status: 200 }));
    const result = await getPublicProfile("GhostWriter");
    expect(result.status).toBe("ok");
    const [url, init] = spy.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("https://api.test/api/public/profiles/ghostwriter");
    expect((init as RequestInit).cache).toBe("no-store");
    expect((init as RequestInit).headers).toBeUndefined();
    expect((init as RequestInit).credentials).toBeUndefined();
  });

  it("maps 404 to not_found and failures to unavailable", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(new Response("{}", { status: 404 }));
    expect(await getPublicProfile("nobody")).toEqual({ status: "not_found" });
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(new Response("{}", { status: 500 }));
    expect(await getPublicProfile("nobody")).toEqual({ status: "unavailable" });
    vi.spyOn(globalThis, "fetch").mockRejectedValueOnce(new Error("down"));
    expect(await getPublicProfile("nobody")).toEqual({ status: "unavailable" });
  });

  it("does not call the API for something that cannot be a handle", async () => {
    const spy = vi.spyOn(globalThis, "fetch");
    expect(await getPublicProfile("../../etc/passwd")).toEqual({ status: "not_found" });
    expect(await getPublicAvatar("a b")).toBeNull();
    expect(spy).not.toHaveBeenCalled();
  });

  it("returns the avatar only on success", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(new Response("", { status: 404 }));
    expect(await getPublicAvatar("ghostwriter")).toBeNull();
    vi.spyOn(globalThis, "fetch").mockResolvedValueOnce(
      new Response(new Uint8Array([1, 2]), {
        status: 200,
        headers: { "content-type": "image/png" },
      }),
    );
    expect((await getPublicAvatar("ghostwriter"))?.mime).toBe("image/png");
  });
});
