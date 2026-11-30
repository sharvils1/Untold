import { ApiError, api } from "@/lib/api/client";

export const dynamic = "force-dynamic";

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

/**
 * Streams the owner's picture. The API checks ownership; this handler adds the user's token on the
 * server so the browser never holds it and no public or signed URL exists.
 */
export async function GET(_request: Request, ctx: { params: Promise<{ avatarId: string }> }) {
  const { avatarId } = await ctx.params;
  if (!UUID.test(avatarId)) return new Response("Not found", { status: 404 });
  try {
    const { data, mime } = await api.getAvatarImage(avatarId);
    return new Response(data, {
      headers: {
        "Content-Type": mime,
        "Cache-Control": "private, no-store",
        "X-Content-Type-Options": "nosniff",
      },
    });
  } catch (error) {
    if (error instanceof ApiError && error.status === 401) {
      return new Response("Unauthorized", { status: 401 });
    }
    if (error instanceof ApiError && error.status === 404) {
      return new Response("Not found", { status: 404 });
    }
    return new Response("The picture could not be loaded.", { status: 502 });
  }
}
