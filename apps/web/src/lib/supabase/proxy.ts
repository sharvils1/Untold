import { createServerClient } from "@supabase/ssr";
import { NextResponse, type NextRequest } from "next/server";
import { ConfigurationError, readPublicConfig } from "@/lib/config";

/**
 * Refresh the session, verify its claims against the project's signing keys, and gate /app.
 * This is a convenience gate for the UI. The API independently verifies every token.
 */
export async function guardRequest(request: NextRequest): Promise<NextResponse> {
  const { pathname, search } = request.nextUrl;
  const protectedPath = pathname === "/app" || pathname.startsWith("/app/");
  const authPage = pathname === "/sign-in" || pathname === "/sign-up";
  if (!protectedPath && !authPage) return NextResponse.next({ request });

  let config;
  try {
    config = readPublicConfig();
  } catch (e) {
    if (!(e instanceof ConfigurationError)) throw e;
    // Never let a misconfigured deployment expose the protected area.
    return protectedPath
      ? NextResponse.redirect(new URL("/sign-in", request.url))
      : NextResponse.next({ request });
  }

  let response = NextResponse.next({ request });
  const supabase = createServerClient(config.supabaseUrl, config.supabaseAnonKey, {
    cookies: {
      getAll: () => request.cookies.getAll(),
      setAll(list) {
        list.forEach(({ name, value }) => request.cookies.set(name, value));
        response = NextResponse.next({ request });
        list.forEach(({ name, value, options }) => response.cookies.set(name, value, options));
      },
    },
  });

  let signedIn = false;
  try {
    const { data } = await supabase.auth.getClaims();
    signedIn = Boolean(data?.claims?.sub);
  } catch {
    signedIn = false;
  }

  const redirectTo = (path: string, params?: Record<string, string>) => {
    const url = new URL(path, request.url);
    Object.entries(params ?? {}).forEach(([k, v]) => url.searchParams.set(k, v));
    const redirect = NextResponse.redirect(url);
    response.cookies.getAll().forEach((c) => redirect.cookies.set(c));
    return redirect;
  };

  if (protectedPath && !signedIn) return redirectTo("/sign-in", { next: pathname + search });
  if (authPage && signedIn) return redirectTo("/app");
  return response;
}
