import type { NextRequest } from "next/server";
import { guardPublicPage } from "@/lib/public/guard";
import { guardRequest } from "@/lib/supabase/proxy";

export async function proxy(request: NextRequest) {
  return (await guardPublicPage(request)) ?? guardRequest(request);
}

export const config = {
  matcher: ["/app/:path*", "/sign-in", "/sign-up", "/u/:handle"],
};
