import { createServerClient } from "@supabase/ssr";
import { cookies } from "next/headers";
import { readPublicConfig } from "@/lib/config";

/** Server-side client bound to the request cookies (Server Components, Server Actions). */
export async function createServerSupabase() {
  const { supabaseUrl, supabaseAnonKey } = readPublicConfig();
  const store = await cookies();
  return createServerClient(supabaseUrl, supabaseAnonKey, {
    cookies: {
      getAll: () => store.getAll(),
      setAll(list) {
        try {
          list.forEach(({ name, value, options }) => store.set(name, value, options));
        } catch {
          // Called from a Server Component: the proxy already refreshed the session cookies.
        }
      },
    },
  });
}
