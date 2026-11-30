/**
 * Reads public profiles. No token is ever sent: a visitor and the owner see the same thing, and the
 * API decides what that is. Every read revalidates (`no-store`), so an unpublish shows at once.
 */
import { readPublicConfig } from "@/lib/config";
import type { PublicProfileBody } from "./types";

export type PublicResult =
  | { status: "ok"; profile: PublicProfileBody }
  | { status: "not_found" }
  | { status: "unavailable" };

const HANDLE = /^[A-Za-z0-9_]{3,24}$/;

export async function getPublicProfile(handle: string): Promise<PublicResult> {
  if (!HANDLE.test(handle)) return { status: "not_found" };
  try {
    const { apiBaseUrl } = readPublicConfig();
    const response = await fetch(`${apiBaseUrl}/api/public/profiles/${handle.toLowerCase()}`, {
      cache: "no-store",
      signal: AbortSignal.timeout(8_000),
    });
    if (response.status === 404) return { status: "not_found" };
    if (!response.ok) return { status: "unavailable" };
    return { status: "ok", profile: (await response.json()) as PublicProfileBody };
  } catch {
    return { status: "unavailable" };
  }
}

export async function getPublicAvatar(
  handle: string,
): Promise<{ data: ArrayBuffer; mime: string } | null> {
  if (!HANDLE.test(handle)) return null;
  try {
    const { apiBaseUrl } = readPublicConfig();
    const response = await fetch(
      `${apiBaseUrl}/api/public/profiles/${handle.toLowerCase()}/avatar`,
      { cache: "no-store", signal: AbortSignal.timeout(15_000) },
    );
    if (!response.ok) return null;
    return {
      data: await response.arrayBuffer(),
      mime: response.headers.get("content-type") ?? "application/octet-stream",
    };
  } catch {
    return null;
  }
}
