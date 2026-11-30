"use server";

import { ApiError, api } from "@/lib/api/client";
import type { Decision } from "@/lib/api/types";
import type { DecisionActionResult } from "@/lib/extraction/types";

export async function decideAction(
  discoveryId: string,
  decision: Decision,
): Promise<DecisionActionResult> {
  try {
    await api.decide(String(discoveryId), decision);
    return { ok: true };
  } catch (e) {
    if (e instanceof ApiError) {
      if (e.status === 401 || e.code === "unauthenticated") {
        return { ok: false, code: "unauthenticated", message: "Your session has ended." };
      }
      if (e.status === 404) {
        return { ok: false, code: "not_found", message: "This discovery is no longer here." };
      }
      if (e.status === 422) return { ok: false, code: "invalid", message: e.message };
      if (e.code === "api_unreachable" || e.status === 503) {
        return {
          ok: false,
          code: "unavailable",
          message: "The mirror cannot be reached. Try again.",
        };
      }
    }
    return { ok: false, code: "error", message: "Something went wrong. Nothing was changed." };
  }
}
