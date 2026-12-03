import { NextResponse, type NextRequest } from "next/server";
import { findPath } from "@/copy/judges";
import { isDemoHandle } from "@/lib/judge/demo-world";
import { guardPublicPage } from "@/lib/public/guard";
import { guardRequest } from "@/lib/supabase/proxy";

const decode = (raw: string): string => {
  try {
    return decodeURIComponent(raw);
  } catch {
    return raw; // a malformed escape never matches anything
  }
};

/**
 * An unknown judge path, or a handle that is not a demo person, gets a real HTTP 404 (the root
 * loading boundary would otherwise make it a soft 404). `/judges/demo` is the public demo itself.
 */
function guardJudgePath(request: NextRequest): NextResponse | null {
  const missing = () =>
    NextResponse.rewrite(new URL("/judges-missing", request.url), { status: 404 });
  const person = /^\/judges\/demo\/people\/([^/]+)\/?$/.exec(request.nextUrl.pathname);
  if (person) return isDemoHandle(decode(person[1]!)) ? null : missing();
  const match = /^\/judges\/([^/]+)\/?$/.exec(request.nextUrl.pathname);
  if (!match) return null;
  const slug = decode(match[1]!);
  return slug === "demo" || findPath(slug) ? null : missing();
}

export async function proxy(request: NextRequest) {
  return guardJudgePath(request) ?? (await guardPublicPage(request)) ?? guardRequest(request);
}

export const config = {
  matcher: [
    "/app/:path*",
    "/sign-in",
    "/sign-up",
    "/u/:handle",
    "/judges/:slug",
    "/judges/demo/people/:handle",
  ],
};
