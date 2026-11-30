import { createServerSupabase } from "@/lib/supabase/server";

/** Whether the request has a verified session. Never throws: misconfiguration means signed out. */
export async function isSignedIn(): Promise<boolean> {
  try {
    const supabase = await createServerSupabase();
    const { data } = await supabase.auth.getClaims();
    return Boolean(data?.claims?.sub);
  } catch {
    return false;
  }
}
