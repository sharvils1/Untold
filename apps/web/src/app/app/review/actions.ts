"use server";

import { ApiError, api } from "@/lib/api/client";
import type { DeleteActionResult } from "@/lib/extraction/types";

export async function deleteImportAction(extractionId: string): Promise<DeleteActionResult> {
  try {
    await api.deleteImport(String(extractionId));
    return { ok: true };
  } catch (e) {
    if (e instanceof ApiError) {
      if (e.status === 401 || e.code === "unauthenticated") {
        return { ok: false, code: "unauthenticated", message: "Your session has ended." };
      }
      if (e.status === 404) {
        return { ok: false, code: "not_found", message: "This import is already gone." };
      }
      if (e.code === "api_unreachable" || e.status === 503) {
        return {
          ok: false,
          code: "unavailable",
          message: "The mirror cannot be reached. Nothing was deleted.",
        };
      }
    }
    return { ok: false, code: "error", message: "Something went wrong. Nothing was deleted." };
  }
}
