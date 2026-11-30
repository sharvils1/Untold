import { createBrowserClient } from "@supabase/ssr";
import { readPublicConfig } from "@/lib/config";
import { createSupabaseAdapter } from "@/lib/auth/supabase-adapter";
import type { AuthAdapter } from "@/lib/auth/types";

/** Browser auth adapter. Uses only the public URL and anon key. */
export function createBrowserAuthAdapter(): AuthAdapter {
  const { supabaseUrl, supabaseAnonKey } = readPublicConfig();
  return createSupabaseAdapter(createBrowserClient(supabaseUrl, supabaseAnonKey));
}
