/**
 * The single typed client for the UNTOLD API. It runs on the server only (Server Components and
 * Server Actions): it reads the user's access token from the session cookies and forwards it as a
 * Bearer token. The API verifies the token itself and derives the user id from it. This client never
 * sends a user id, and the browser never receives a path to the API.
 */
import { readPublicConfig } from "@/lib/config";
import { createServerSupabase } from "@/lib/supabase/server";
import type {
  Decision,
  DeleteResult,
  Discovery,
  ExtractionReview,
  ExtractionSummary,
  ImportResult,
  Interest,
  Profile,
  ProfileInput,
  PromptResult,
  Provider,
  ReconDecisionInput,
  ReconGroup,
  ReconRunResult,
  ReconciliationView,
} from "./types";

export class ApiError extends Error {
  constructor(
    readonly code: string,
    message: string,
    readonly status: number,
    readonly details?: { path: (string | number)[] | string; message: string }[],
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function accessToken(): Promise<string> {
  const supabase = await createServerSupabase();
  const { data } = await supabase.auth.getSession();
  if (!data.session?.access_token) {
    throw new ApiError("unauthenticated", "You are not signed in.", 401);
  }
  return data.session.access_token;
}

async function request<T>(
  path: string,
  init: { method?: string; body?: unknown } = {},
): Promise<T> {
  const token = await accessToken();
  const { apiBaseUrl } = readPublicConfig();
  let response: Response;
  try {
    response = await fetch(`${apiBaseUrl}${path}`, {
      method: init.method ?? "GET",
      cache: "no-store",
      headers: {
        Authorization: `Bearer ${token}`,
        ...(init.body === undefined ? {} : { "Content-Type": "application/json" }),
      },
      body: init.body === undefined ? undefined : JSON.stringify(init.body),
      signal: AbortSignal.timeout(10_000),
    });
  } catch {
    throw new ApiError("api_unreachable", "The mirror could not be reached.", 0);
  }
  if (response.ok) return (await response.json()) as T;
  let body: { code?: string; message?: string; details?: ApiError["details"] } = {};
  try {
    body = await response.json();
  } catch {
    // Non-JSON error body (for example from a proxy): fall through to the generic error.
  }
  throw new ApiError(
    body.code ?? "http_error",
    body.message ?? "Something went wrong.",
    response.status,
    body.details,
  );
}

export const api = {
  getMe: () => request<Profile>("/api/me"),
  saveProfile: (input: ProfileInput) =>
    request<Profile>("/api/me/profile", { method: "PUT", body: input }),
  getInterests: () => request<Interest[]>("/api/interests"),
  getProviders: () => request<Provider[]>("/api/extraction/providers"),
  getPrompt: (provider: string) =>
    request<PromptResult>(`/api/extraction/prompt?provider=${encodeURIComponent(provider)}`),
  importResponse: (provider: string, text: string) =>
    request<ImportResult>("/api/extraction/imports", { method: "POST", body: { provider, text } }),
  getImports: () => request<ExtractionSummary[]>("/api/extraction/imports"),
  getImport: (extractionId: string) =>
    request<ExtractionReview>(`/api/extraction/imports/${encodeURIComponent(extractionId)}`),
  deleteImport: (extractionId: string) =>
    request<DeleteResult>(`/api/extraction/imports/${encodeURIComponent(extractionId)}`, {
      method: "DELETE",
    }),
  getReconciliation: () => request<ReconciliationView>("/api/reconciliation/latest"),
  createReconciliationRun: () =>
    request<ReconRunResult>("/api/reconciliation/runs", { method: "POST" }),
  decideGroup: (groupId: string, body: ReconDecisionInput) =>
    request<ReconGroup>(`/api/reconciliation/groups/${encodeURIComponent(groupId)}/decisions`, {
      method: "POST",
      body,
    }),
  decide: (discoveryId: string, decision: Decision) =>
    request<Discovery>(`/api/review/discoveries/${encodeURIComponent(discoveryId)}`, {
      method: "PATCH",
      body: decision,
    }),
};
