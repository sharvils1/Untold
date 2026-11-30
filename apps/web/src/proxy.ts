import type { NextRequest } from "next/server";
import { guardRequest } from "@/lib/supabase/proxy";

export function proxy(request: NextRequest) {
  return guardRequest(request);
}

export const config = {
  matcher: ["/app/:path*", "/sign-in", "/sign-up"],
};
