import { NextResponse, type NextRequest } from "next/server";
import { readPublicConfig } from "@/lib/config";

const PUBLIC_PAGE = /^\/u\/[A-Za-z0-9_]{1,64}\/?$/;

/**
 * Gives an unpublished, unknown or invalid handle a real HTTP 404.
 *
 * Why here: the app has a root loading boundary, so a Server Component that calls notFound() has
 * already started streaming with status 200 (a soft 404). The proxy runs before any rendering, asks
 * the API, and answers 404 itself. The page still handles not_found for safety. It never sends
 * credentials and falls through (the page shows its own error state) if the API cannot be reached.
 */
export async function guardPublicPage(request: NextRequest): Promise<NextResponse | null> {
  if (!PUBLIC_PAGE.test(request.nextUrl.pathname)) return null;
  const handle = (request.nextUrl.pathname.split("/")[2] ?? "").toLowerCase();
  try {
    const { apiBaseUrl } = readPublicConfig();
    const response = await fetch(
      `${apiBaseUrl}/api/public/profiles/${encodeURIComponent(handle)}`,
      {
        cache: "no-store",
        signal: AbortSignal.timeout(5_000),
      },
    );
    if (response.status === 404) {
      const missing = NextResponse.rewrite(new URL("/u-missing", request.url), { status: 404 });
      missing.headers.set("Cache-Control", "no-store");
      return missing;
    }
  } catch {
    // Misconfigured or unreachable: let the page render its own honest error state.
  }
  return null;
}
