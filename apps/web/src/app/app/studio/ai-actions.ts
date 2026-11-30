"use server";

import { ApiError, api } from "@/lib/api/client";
import type {
  AiCreateResult,
  AiPreview,
  Avatar,
  AvatarPreview,
  AvatarSpec,
  CardRecord,
} from "@/lib/api/types";

/** What the AI forms receive. `code` is the API's stable code; messages are safe to show. */
export type AiResult<T> =
  { ok: true; data: T } | { ok: false; code: string; message: string; unauthenticated?: boolean };

async function run<T>(work: () => Promise<T>): Promise<AiResult<T>> {
  try {
    return { ok: true, data: await work() };
  } catch (e) {
    if (e instanceof ApiError) {
      if (e.status === 401 || e.code === "unauthenticated") {
        return {
          ok: false,
          code: "unauthenticated",
          message: "Your session has ended.",
          unauthenticated: true,
        };
      }
      if (e.code === "api_unreachable") {
        return {
          ok: false,
          code: "api_unreachable",
          message: "The mirror cannot be reached. Nothing was changed.",
        };
      }
      return { ok: false, code: e.code, message: e.message };
    }
    return { ok: false, code: "error", message: "Something went wrong. Nothing was changed." };
  }
}

// ---- card wording ---------------------------------------------------------------------------

export async function previewProposalsAction(ids: string[]): Promise<AiResult<AiPreview>> {
  return run(() => api.previewProposals(ids.map(String)));
}

export async function createProposalsAction(
  ids: string[],
  expectedIdentityRevision: number,
  payloadHash: string,
): Promise<AiResult<AiCreateResult>> {
  return run(() =>
    api.createProposals({
      attribute_ids: ids.map(String),
      expected_identity_revision: Number(expectedIdentityRevision),
      payload_hash: String(payloadHash),
    }),
  );
}

export async function acceptProposalAction(
  id: string,
  body: { title?: string; description?: string; expected_version?: number },
): Promise<AiResult<{ card: CardRecord; created: boolean }>> {
  return run(async () => {
    const result = await api.acceptProposal(String(id), body);
    return { card: result.card, created: result.card.revision === 1 };
  });
}

export async function rejectProposalAction(id: string): Promise<AiResult<{ status: "rejected" }>> {
  return run(() => api.rejectProposal(String(id)));
}

// ---- avatars --------------------------------------------------------------------------------

export async function previewAvatarAction(spec: AvatarSpec): Promise<AiResult<AvatarPreview>> {
  return run(() => api.previewAvatar(spec));
}

/** The form carries the choices, the confirmed prompt hash, the consent and an optional photo. */
export async function startAvatarAction(form: FormData): Promise<AiResult<Avatar>> {
  return run(() => api.startAvatar(form));
}

export async function regenerateAvatarAction(
  id: string,
  promptHash: string,
): Promise<AiResult<Avatar>> {
  return run(() => api.regenerateAvatar(String(id), String(promptHash)));
}

export async function pollAvatarAction(id: string): Promise<AiResult<Avatar>> {
  return run(() => api.getAvatar(String(id)));
}

export async function selectAvatarAction(id: string): Promise<AiResult<Avatar>> {
  return run(() => api.selectAvatar(String(id)));
}

export async function deleteAvatarAction(id: string): Promise<AiResult<{ deleted: boolean }>> {
  return run(() => api.deleteAvatar(String(id)));
}
