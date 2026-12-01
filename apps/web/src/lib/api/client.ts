/**
 * The single typed client for the UNTOLD API. It runs on the server only (Server Components and
 * Server Actions): it reads the user's access token from the session cookies and forwards it as a
 * Bearer token. The API verifies the token itself and derives the user id from it. This client never
 * sends a user id, and the browser never receives a path to the API.
 */
import { readPublicConfig } from "@/lib/config";
import { createServerSupabase } from "@/lib/supabase/server";
import type {
  AiCreateResult,
  AiPreview,
  AiProposal,
  AiStatus,
  AttributeUpdate,
  Avatar,
  AvatarList,
  CircleCardInfo,
  CircleDetail,
  CircleInput,
  AvatarPreview,
  AvatarSpec,
  CardClaimProvenance,
  CardEdit,
  CardGenerateResult,
  CardList,
  CardRecord,
  CardRegenerate,
  CardRevision,
  CardRevisionSummary,
  Decision,
  DeleteResult,
  Discovery,
  DiscoverItem,
  ExtractionReview,
  ExtractionSummary,
  IdentityAttribute,
  IdentityAttributeDetail,
  IdentityRevision,
  IdentityView,
  ImportResult,
  Interest,
  MyCircles,
  Notices,
  PeopleKind,
  Profile,
  ProfileInput,
  PromotionInput,
  PromptResult,
  Provider,
  PublishChoices,
  PublishPreview,
  PublishState,
  ReconDecisionInput,
  ReconGroup,
  ReconRunResult,
  ReconciliationView,
  Related,
  Snapshot,
  SnapshotSummary,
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

async function send(
  path: string,
  init: { method?: string; body?: unknown; form?: FormData; timeoutMs?: number },
): Promise<Response> {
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
      body: init.form ?? (init.body === undefined ? undefined : JSON.stringify(init.body)),
      signal: AbortSignal.timeout(init.timeoutMs ?? 10_000),
    });
  } catch {
    throw new ApiError("api_unreachable", "The mirror could not be reached.", 0);
  }
  return response;
}

async function request<T>(
  path: string,
  init: { method?: string; body?: unknown; form?: FormData; timeoutMs?: number } = {},
): Promise<T> {
  const response = await send(path, init);
  if (response.ok) return (await response.json()) as T;
  return fail(response);
}

async function fail(response: Response): Promise<never> {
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
  deleteAccount: async (phrase: string): Promise<void> => {
    const response = await send("/api/account/delete", {
      method: "POST",
      body: { confirm: true, phrase },
      timeoutMs: 60_000,
    });
    if (!response.ok) await fail(response);
  },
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
  getIdentity: () => request<IdentityView>("/api/identity"),
  getIdentityAttribute: (id: string) =>
    request<IdentityAttributeDetail>(`/api/identity/attributes/${encodeURIComponent(id)}`),
  promote: (body: PromotionInput) =>
    request<{ revision: number; attributes: IdentityAttribute[] }>("/api/identity/promotions", {
      method: "POST",
      body,
    }),
  authorAttribute: (body: { category: string; label: string; value: string }) =>
    request<IdentityAttribute>("/api/identity/attributes", { method: "POST", body }),
  updateAttribute: (id: string, body: AttributeUpdate) =>
    request<IdentityAttribute>(`/api/identity/attributes/${encodeURIComponent(id)}`, {
      method: "PATCH",
      body,
    }),
  removeAttribute: (id: string, expectedVersion: number) =>
    request<IdentityAttribute>(`/api/identity/attributes/${encodeURIComponent(id)}/remove`, {
      method: "POST",
      body: { expected_version: expectedVersion },
    }),
  restoreAttribute: (id: string, expectedVersion: number) =>
    request<IdentityAttribute>(`/api/identity/attributes/${encodeURIComponent(id)}/restore`, {
      method: "POST",
      body: { expected_version: expectedVersion },
    }),
  getRevisions: () => request<IdentityRevision[]>("/api/identity/revisions"),
  getSnapshots: () => request<SnapshotSummary[]>("/api/identity/snapshots"),
  getSnapshot: (id: string) =>
    request<Snapshot>(`/api/identity/snapshots/${encodeURIComponent(id)}`),
  saveSnapshot: (expectedRevision: number) =>
    request<{ status: "created" | "unchanged"; snapshot: Snapshot }>("/api/identity/snapshots", {
      method: "POST",
      body: { expected_revision: expectedRevision },
    }),
  decide: (discoveryId: string, decision: Decision) =>
    request<Discovery>(`/api/review/discoveries/${encodeURIComponent(discoveryId)}`, {
      method: "PATCH",
      body: decision,
    }),
  getCards: () => request<CardList>("/api/cards"),
  generateCards: (expectedIdentityRevision: number) =>
    request<CardGenerateResult>("/api/cards/generate", {
      method: "POST",
      body: { expected_identity_revision: expectedIdentityRevision },
    }),
  getCard: (id: string) => request<CardRecord>(`/api/cards/${encodeURIComponent(id)}`),
  getCardProvenance: (id: string) =>
    request<{ claims: CardClaimProvenance[] }>(`/api/cards/${encodeURIComponent(id)}/provenance`),
  getCardRevisions: (id: string) =>
    request<CardRevisionSummary[]>(`/api/cards/${encodeURIComponent(id)}/revisions`),
  getCardRevision: (id: string, revision: number) =>
    request<CardRevision>(`/api/cards/${encodeURIComponent(id)}/revisions/${revision}`),
  editCard: (id: string, body: CardEdit) =>
    request<CardRecord>(`/api/cards/${encodeURIComponent(id)}`, { method: "PATCH", body }),
  regenerateCard: (id: string, body: CardRegenerate) =>
    request<{ status: "created" | "unchanged"; card: CardRecord; dropped: string[] }>(
      `/api/cards/${encodeURIComponent(id)}/regenerate`,
      { method: "POST", body },
    ),
  getAiStatus: () => request<AiStatus>("/api/ai/status"),
  previewProposals: (attributeIds: string[]) =>
    request<AiPreview>("/api/cards/ai/preview", {
      method: "POST",
      body: { attribute_ids: attributeIds },
    }),
  createProposals: (body: {
    attribute_ids: string[];
    expected_identity_revision: number;
    payload_hash: string;
  }) =>
    request<AiCreateResult>("/api/cards/ai/proposals", {
      method: "POST",
      body,
      timeoutMs: 90_000,
    }),
  listProposals: (status?: string) =>
    request<{ proposals: AiProposal[] }>(
      `/api/cards/ai/proposals${status ? `?status=${encodeURIComponent(status)}` : ""}`,
    ),
  acceptProposal: (
    id: string,
    body: { title?: string; description?: string; expected_version?: number },
  ) =>
    request<{ card: CardRecord; proposal: AiProposal }>(
      `/api/cards/ai/proposals/${encodeURIComponent(id)}/accept`,
      { method: "POST", body },
    ),
  rejectProposal: (id: string) =>
    request<{ status: "rejected" }>(`/api/cards/ai/proposals/${encodeURIComponent(id)}/reject`, {
      method: "POST",
      body: {},
    }),
  previewAvatar: (spec: AvatarSpec) =>
    request<AvatarPreview>("/api/avatars/preview", { method: "POST", body: spec }),
  startAvatar: (form: FormData) =>
    request<Avatar>("/api/avatars", { method: "POST", form, timeoutMs: 30_000 }),
  listAvatars: () => request<AvatarList>("/api/avatars"),
  getAvatar: (id: string) => request<Avatar>(`/api/avatars/${encodeURIComponent(id)}`),
  selectAvatar: (id: string) =>
    request<Avatar>(`/api/avatars/${encodeURIComponent(id)}/select`, { method: "POST", body: {} }),
  regenerateAvatar: (id: string, promptHash: string) =>
    request<Avatar>(`/api/avatars/${encodeURIComponent(id)}/regenerate`, {
      method: "POST",
      body: { prompt_hash: promptHash },
    }),
  deleteAvatar: (id: string) =>
    request<{ deleted: boolean }>(`/api/avatars/${encodeURIComponent(id)}`, { method: "DELETE" }),
  /** The picture bytes, for the owner only. Used by the route handler that proxies them. */
  getAvatarImage: async (id: string): Promise<{ data: ArrayBuffer; mime: string }> => {
    const response = await send(`/api/avatars/${encodeURIComponent(id)}/image`, {
      timeoutMs: 30_000,
    });
    if (!response.ok) return fail(response);
    return {
      data: await response.arrayBuffer(),
      mime: response.headers.get("content-type") ?? "application/octet-stream",
    };
  },
  getPublishState: () => request<PublishState>("/api/me/public-profile"),
  setHandle: (handle: string) =>
    request<PublishState>("/api/me/public-profile/handle", { method: "PUT", body: { handle } }),
  previewPublic: (choices: PublishChoices) =>
    request<PublishPreview>("/api/me/public-profile/preview", { method: "POST", body: choices }),
  publishProfile: (choices: PublishChoices, previewHash: string) =>
    request<PublishState>("/api/me/public-profile/publish", {
      method: "POST",
      body: { choices, preview_hash: previewHash, confirm: true },
    }),
  unpublishProfile: () =>
    request<PublishState>("/api/me/public-profile/unpublish", { method: "POST", body: {} }),
  // ---- social (spec 10). Handles identify people; the API never returns a user id. ----
  discover: () => request<DiscoverItem[]>("/api/discover?limit=20"),
  people: (kind: PeopleKind) => request<Related[]>(`/api/people/${kind}`),
  follow: (handle: string) =>
    request<{ following: boolean }>(`/api/follows/${encodeURIComponent(handle)}`, {
      method: "POST",
      body: {},
    }),
  unfollow: (handle: string) =>
    request<{ following: boolean }>(`/api/follows/${encodeURIComponent(handle)}`, {
      method: "DELETE",
    }),
  connect: (handle: string) =>
    request<{ state: string; id: string | null }>("/api/connections", {
      method: "POST",
      body: { handle },
    }),
  answerConnection: (id: string, accept: boolean) =>
    request<{ state: string }>(
      `/api/connections/${encodeURIComponent(id)}/${accept ? "accept" : "decline"}`,
      { method: "POST", body: {} },
    ),
  endConnection: (id: string) =>
    request<{ state: string }>(`/api/connections/${encodeURIComponent(id)}`, { method: "DELETE" }),
  block: (handle: string) =>
    request<{ blocked: boolean }>("/api/blocks", { method: "POST", body: { handle } }),
  unblock: (id: string) =>
    request<{ blocked: boolean }>(`/api/blocks/${encodeURIComponent(id)}`, { method: "DELETE" }),
  notifications: () => request<Notices>("/api/notifications"),
  markNotificationsRead: () =>
    request<{ updated: number }>("/api/notifications/read", { method: "POST", body: {} }),
  myCircles: () => request<MyCircles>("/api/circles"),
  discoverCircles: () => request<CircleCardInfo[]>("/api/circles/discover?limit=20"),
  getCircle: (id: string) => request<CircleDetail>(`/api/circles/${encodeURIComponent(id)}`),
  createCircle: (body: CircleInput) =>
    request<{ id: string }>("/api/circles", { method: "POST", body }),
  updateCircle: (id: string, body: CircleInput) =>
    request<{ id: string }>(`/api/circles/${encodeURIComponent(id)}`, { method: "PATCH", body }),
  deleteCircle: (id: string) =>
    request<{ deleted: boolean }>(`/api/circles/${encodeURIComponent(id)}`, { method: "DELETE" }),
  joinCircle: (id: string) =>
    request<{ state: string }>(`/api/circles/${encodeURIComponent(id)}/join`, {
      method: "POST",
      body: {},
    }),
  leaveCircle: (id: string) =>
    request<{ state: string }>(`/api/circles/${encodeURIComponent(id)}/leave`, {
      method: "POST",
      body: {},
    }),
  answerCircleRequest: (id: string, approve: boolean) =>
    request<{ state: string }>(
      `/api/circles/requests/${encodeURIComponent(id)}/${approve ? "approve" : "deny"}`,
      { method: "POST", body: {} },
    ),
  removeCircleMember: (id: string, ban: boolean) =>
    request<{ removed: boolean }>(
      `/api/circles/members/${encodeURIComponent(id)}?ban=${ban ? "true" : "false"}`,
      { method: "DELETE" },
    ),
  setCircleRole: (id: string, role: "moderator" | "member") =>
    request<{ role: string }>(`/api/circles/members/${encodeURIComponent(id)}/role`, {
      method: "POST",
      body: { role },
    }),
  deleteCard: (id: string) =>
    request<{ deleted: boolean; revisions_deleted: number }>(
      `/api/cards/${encodeURIComponent(id)}`,
      { method: "DELETE" },
    ),
};
