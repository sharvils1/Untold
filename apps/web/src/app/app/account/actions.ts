"use server";

import { ApiError, api } from "@/lib/api/client";
import { createServerSupabase } from "@/lib/supabase/server";

export type DeleteAccountResult =
  | { ok: true }
  | { ok: false; code: "unauthenticated" | "invalid" | "unavailable" | "error"; message: string };

/** Permanently deletes the signed-in account. The API checks the typed phrase again. */
export async function deleteAccountAction(phrase: string): Promise<DeleteAccountResult> {
  try {
    await api.deleteAccount(phrase);
  } catch (e) {
    if (e instanceof ApiError) {
      if (e.status === 401) {
        return { ok: false, code: "unauthenticated", message: "Your session has ended." };
      }
      if (e.status === 422) return { ok: false, code: "invalid", message: e.message };
      if (e.code === "api_unreachable" || e.status === 503) {
        return {
          ok: false,
          code: "unavailable",
          message: "Account deletion is not available right now. Nothing was deleted.",
        };
      }
      if (e.status === 502) return { ok: false, code: "error", message: e.message };
    }
    return { ok: false, code: "error", message: "Something went wrong. Try again." };
  }
  try {
    // The account is gone. Forget the session cookies here without calling the auth server.
    const supabase = await createServerSupabase();
    await supabase.auth.signOut({ scope: "local" });
  } catch {
    // The cookies expire with the token; the deleted user cannot use them for anything.
  }
  return { ok: true };
}
