"use server";

import { ApiError, api } from "@/lib/api/client";
import type { AttributeUpdate, PromotionInput } from "@/lib/api/types";

export type IdentityActionResult =
  | { ok: true; id?: string; status?: "created" | "unchanged" }
  | {
      ok: false;
      code: "unauthenticated" | "stale" | "invalid" | "not_found" | "unavailable" | "error";
      message: string;
    };

function failure(e: unknown): IdentityActionResult {
  if (e instanceof ApiError) {
    if (e.status === 401 || e.code === "unauthenticated") {
      return { ok: false, code: "unauthenticated", message: "Your session has ended." };
    }
    if (
      ["stale_run", "decision_changed", "stale_attribute", "stale_identity"].includes(e.code) ||
      e.code === "already_in_identity" ||
      e.code === "already_promoted"
    ) {
      return { ok: false, code: "stale", message: e.message };
    }
    if (e.status === 404) {
      return { ok: false, code: "not_found", message: "This is no longer here." };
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

async function run(work: () => Promise<IdentityActionResult>): Promise<IdentityActionResult> {
  try {
    return await work();
  } catch (e) {
    return failure(e);
  }
}

export async function promoteAction(body: PromotionInput): Promise<IdentityActionResult> {
  return run(async () => {
    const result = await api.promote(body);
    return { ok: true, id: result.attributes[0]?.id };
  });
}

export async function authorAction(body: {
  category: string;
  label: string;
  value: string;
}): Promise<IdentityActionResult> {
  return run(async () => ({ ok: true, id: (await api.authorAttribute(body)).id }));
}

export async function updateAction(
  id: string,
  body: AttributeUpdate,
): Promise<IdentityActionResult> {
  return run(async () => {
    await api.updateAttribute(String(id), body);
    return { ok: true };
  });
}

export async function removeAction(id: string, version: number): Promise<IdentityActionResult> {
  return run(async () => {
    await api.removeAttribute(String(id), version);
    return { ok: true };
  });
}

export async function restoreAction(id: string, version: number): Promise<IdentityActionResult> {
  return run(async () => {
    await api.restoreAttribute(String(id), version);
    return { ok: true };
  });
}

export async function saveSnapshotAction(expectedRevision: number): Promise<IdentityActionResult> {
  return run(async () => {
    const result = await api.saveSnapshot(expectedRevision);
    return { ok: true, id: result.snapshot.id, status: result.status };
  });
}
