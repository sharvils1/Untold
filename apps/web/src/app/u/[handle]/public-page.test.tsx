import { render } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { publicFixture } from "@/components/public/fixtures";

const state = vi.hoisted(() => ({ result: null as unknown }));
vi.mock("next/navigation", () => ({
  notFound: () => {
    throw new Error("NEXT_NOT_FOUND");
  },
}));
vi.mock("@/lib/api/public", () => ({ getPublicProfile: async () => state.result }));

import PublicProfilePage, { generateMetadata } from "./page";

const params = (handle = "ghostwriter") => ({ params: Promise.resolve({ handle }) });

describe("/u/[handle]", () => {
  beforeEach(() => {
    state.result = { status: "ok", profile: publicFixture() };
  });

  it("builds metadata only from the public body and asks not to be indexed", async () => {
    const m = await generateMetadata(params());
    expect(m.title).toBe("Ghost Writer (@ghostwriter)");
    expect(m.description).toBe("I write at night.");
    expect(m.robots).toEqual({ index: false, follow: false });
    expect(JSON.stringify(m)).not.toMatch(/user_id|email|evidence/);
  });

  it("uses a neutral description when there is no introduction", async () => {
    state.result = {
      status: "ok",
      profile: publicFixture({ introduction: null, display_name: null }),
    };
    const m = await generateMetadata(params());
    expect(m.title).toBe("@ghostwriter");
    expect(m.description).toContain("@ghostwriter");
  });

  it("gives an unpublished or unknown handle the plain not-found page", async () => {
    state.result = { status: "not_found" };
    await expect(PublicProfilePage(params())).rejects.toThrow("NEXT_NOT_FOUND");
    const m = await generateMetadata(params());
    expect(m.title).toBe("No reflection here");
    expect(m.robots).toEqual({ index: false, follow: false });
  });

  it("shows an honest error when the API is down, not a not-found", async () => {
    state.result = { status: "unavailable" };
    const { getByRole } = render(await PublicProfilePage(params()));
    expect(getByRole("alert")).toHaveTextContent(/clouded/i);
  });

  it("points the avatar at the same-origin route only when one is published", async () => {
    const { container } = render(await PublicProfilePage(params()));
    expect(container.querySelector("img")?.getAttribute("src")).toBe("/u/ghostwriter/avatar");
    state.result = { status: "ok", profile: publicFixture({ has_avatar: false }) };
    const again = render(await PublicProfilePage(params()));
    expect(again.container.querySelector("img")).toBeNull();
  });
});
