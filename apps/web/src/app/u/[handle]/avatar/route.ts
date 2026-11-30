import { getPublicAvatar } from "@/lib/api/public";

export const dynamic = "force-dynamic";

/**
 * Streams the published avatar of a published profile. No credentials are sent and none are needed:
 * the API answers 404 unless the profile is published and the owner chose this avatar. Every request
 * revalidates, so an unpublished picture disappears at once.
 */
export async function GET(_request: Request, ctx: { params: Promise<{ handle: string }> }) {
  const { handle } = await ctx.params;
  const found = await getPublicAvatar(handle);
  if (!found) {
    return new Response("Not found", { status: 404, headers: { "Cache-Control": "no-store" } });
  }
  return new Response(found.data, {
    headers: {
      "Content-Type": found.mime,
      "Cache-Control": "no-cache",
      "X-Content-Type-Options": "nosniff",
    },
  });
}
