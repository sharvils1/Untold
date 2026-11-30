/**
 * The only thing the UI knows about authentication. Components receive an AuthAdapter and never
 * import a provider SDK, so tests inject a fake and a different provider is a new adapter.
 */
export type SignUpResult =
  | { status: "signed_in" }
  | { status: "confirmation_required" }
  | { status: "error"; message: string };

export type SignInResult = { status: "signed_in" } | { status: "error"; message: string };

export type SignOutResult = { status: "signed_out" } | { status: "error"; message: string };

export interface AuthAdapter {
  signUp(email: string, password: string): Promise<SignUpResult>;
  signInWithPassword(email: string, password: string): Promise<SignInResult>;
  signOut(): Promise<SignOutResult>;
}

export const MIN_PASSWORD_LENGTH = 8;

/** Only same-origin relative paths are honoured after sign-in. Everything else becomes /app. */
export function safeNextPath(next: string | null | undefined): string {
  if (!next || !next.startsWith("/") || next.startsWith("//") || next.includes("\\")) return "/app";
  if (/[\u0000-\u001f]/.test(next)) return "/app";
  if (next !== "/app" && !next.startsWith("/app/") && !next.startsWith("/app?")) return "/app";
  return next;
}
