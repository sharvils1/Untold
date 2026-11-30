import type { SupabaseClient } from "@supabase/supabase-js";
import type { AuthAdapter } from "./types";

const UNREACHABLE = "We could not reach the sign-in service. Check your connection and try again.";

function describe(error: { code?: string; status?: number; name?: string }, fallback: string) {
  switch (error.code) {
    case "invalid_credentials":
      return "That email and password do not match.";
    case "email_not_confirmed":
      return "Confirm your email first, using the link we sent you, then sign in.";
    case "weak_password":
      return "Choose a stronger password (at least 8 characters).";
    case "over_request_rate_limit":
    case "over_email_send_rate_limit":
      return "Too many attempts. Wait a minute and try again.";
    case "signup_disabled":
    case "email_provider_disabled":
      return "Sign-up is not available right now.";
  }
  if (error.status === 429) return "Too many attempts. Wait a minute and try again.";
  if (error.name === "AuthRetryableFetchError" || error.status === 0) return UNREACHABLE;
  return fallback;
}

/** Supabase Auth behind the AuthAdapter interface. Sessions are stored by the client in cookies. */
export function createSupabaseAdapter(client: SupabaseClient): AuthAdapter {
  return {
    async signUp(email, password) {
      try {
        const { data, error } = await client.auth.signUp({ email, password });
        if (error) {
          // Do not reveal whether an address is already registered.
          return {
            status: "error",
            message: describe(
              error,
              "We could not create that account. If you already have one, sign in instead.",
            ),
          };
        }
        return data.session ? { status: "signed_in" } : { status: "confirmation_required" };
      } catch {
        return { status: "error", message: UNREACHABLE };
      }
    },
    async signInWithPassword(email, password) {
      try {
        const { error } = await client.auth.signInWithPassword({ email, password });
        if (error)
          return { status: "error", message: describe(error, "We could not sign you in.") };
        return { status: "signed_in" };
      } catch {
        return { status: "error", message: UNREACHABLE };
      }
    },
    async signOut() {
      try {
        const { error } = await client.auth.signOut();
        if (error) return { status: "error", message: "We could not sign you out. Try again." };
        return { status: "signed_out" };
      } catch {
        return { status: "error", message: UNREACHABLE };
      }
    },
  };
}
