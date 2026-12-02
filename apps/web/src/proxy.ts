import { NextResponse, type NextRequest } from "next/server";
import { findPath } from "@/copy/judges";
import { guardPublicPage } from "@/lib/public/guard";
import { guardRequest } from "@/lib/supabase/proxy";

/** An unknown judge path gets a real HTTP 404 (the root loading boundary would make it a soft 404). */
function guardJudgePath(request: NextRequest): NextResponse | null {
  const match = /^\/judges\/([^/]+)\/?$/.exec(request.nextUrl.pathname);
  if (!match) return null;
  let slug = match[1]!;
  try {
    slug = decodeURIComponent(slug);
  } catch {
    // malformed escape: treat as unknown
  }
  if (findPath(slug)) return null;
  return NextResponse.rewrite(new URL("/judges-missing", request.url), { status: 404 });
}

export async function proxy(request: NextRequest) {
  return guardJudgePath(request) ?? (await guardPublicPage(request)) ?? guardRequest(request);
}

export const config = {
  matcher: ["/app/:path*", "/sign-in", "/sign-up", "/u/:handle", "/judges/:slug"],
};
