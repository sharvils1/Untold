"use server";

import { ApiError, api } from "@/lib/api/client";
import type { CardEdit, CardRegenerate } from "@/lib/api/types";

export type StudioActionResult =
  | { ok: true; id?: string; status?: "created" | "unchanged"; count?: number; dropped?: number }
  | {
      ok: false;
      code: "unauthenticated" | "stale" | "invalid" | "not_found" | "unavailable" | "error";
      message: string;
    };

function failure(e: unknown): StudioActionResult {
  if (e instanceof ApiError) {
    if (e.status === 401 || e.code === "unauthenticated") {
      return { ok: false, code: "unauthenticated", message: "Your session has ended." };
    }
    if (e.code === "stale_identity" || e.code === "stale_card") {
      return { ok: false, code: "stale", message: e.message };
    }
    if (e.status === 404) {
      return { ok: false, code: "not_found", message: "This card is no longer here." };
    }
    if (e.status === 422 || e.status === 409) {
      return { ok: false, code: "invalid", message: e.message };
    }
    if (e.code === "api_unreachable" || e.status === 503) {
      return {
        ok: false,
        code: "unavailable",
        message: "The mirror cannot be reached. Nothing was saved.",
      };
    }
  }
  return { ok: false, code: "error", message: "Something went wrong. Nothing was saved." };
}

async function run(work: () => Promise<StudioActionResult>): Promise<StudioActionResult> {
  try {
    return await work();
  } catch (e) {
    return failure(e);
  }
}

export async function generateAction(
  expectedIdentityRevision: number,
): Promise<StudioActionResult> {
  return run(async () => {
    const result = await api.generateCards(expectedIdentityRevision);
    return { ok: true, count: result.created.length };
  });
}

export async function editAction(id: string, body: CardEdit): Promise<StudioActionResult> {
  return run(async () => {
    await api.editCard(String(id), body);
    return { ok: true };
  });
}

export async function regenerateAction(
  id: string,
  body: CardRegenerate,
): Promise<StudioActionResult> {
  return run(async () => {
    const result = await api.regenerateCard(String(id), body);
    return { ok: true, status: result.status, dropped: result.dropped.length };
  });
}

export async function deleteAction(id: string): Promise<StudioActionResult> {
  return run(async () => {
    await api.deleteCard(String(id));
    return { ok: true };
  });
}
