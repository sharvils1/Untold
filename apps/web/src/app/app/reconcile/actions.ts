"use server";

import { ApiError, api } from "@/lib/api/client";
import type { ReconDecisionInput } from "@/lib/api/types";
import type { ReconActionResult } from "@/lib/extraction/types";

function failure(e: unknown): ReconActionResult {
  if (e instanceof ApiError) {
    if (e.status === 401 || e.code === "unauthenticated") {
      return { ok: false, code: "unauthenticated", message: "Your session has ended." };
    }
    if (e.code === "stale_run" || e.code === "decision_changed") {
      return { ok: false, code: "stale", message: e.message };
    }
    if (e.code === "nothing_to_reconcile")
      return { ok: false, code: "invalid", message: e.message };
    if (e.status === 404) {
      return { ok: false, code: "not_found", message: "This group is no longer here." };
    }
    if (e.status === 422) return { ok: false, code: "invalid", message: e.message };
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

export async function reconcileAction(): Promise<ReconActionResult> {
  try {
    const result = await api.createReconciliationRun();
    return { ok: true, status: result.status };
  } catch (e) {
    return failure(e);
  }
}

export async function decideGroupAction(
  groupId: string,
  body: ReconDecisionInput,
): Promise<ReconActionResult> {
  try {
    await api.decideGroup(String(groupId), body);
    return { ok: true };
  } catch (e) {
    return failure(e);
  }
}
