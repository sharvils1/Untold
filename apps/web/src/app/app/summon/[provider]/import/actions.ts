"use server";

import { ApiError, api } from "@/lib/api/client";
import type { ImportActionResult } from "@/lib/extraction/types";

/**
 * Sends one pasted response to the API for the signed-in user. The text is passed through and never
 * logged or stored here. The owner comes from the session token on the API side.
 */
export async function importResponseAction(
  provider: string,
  text: string,
): Promise<ImportActionResult> {
  try {
    const result = await api.importResponse(String(provider), String(text ?? ""));
    return {
      ok: true,
      status: result.status,
      chunkIndex: result.chunk_index,
      extraction: result.extraction,
      discoveriesAdded: result.discoveries_added,
      warnings: result.warnings,
    };
  } catch (e) {
    if (e instanceof ApiError) {
      if (e.status === 401 || e.code === "unauthenticated") {
        return {
          ok: false,
          code: "unauthenticated",
          message: "Your session has ended. Sign in again.",
        };
      }
      if (e.code === "api_unreachable" || e.status === 503) {
        return {
          ok: false,
          code: "unavailable",
          message:
            "The mirror cannot be reached right now. What you pasted is still here. Try again.",
        };
      }
      return {
        ok: false,
        code: e.code,
        message: e.message,
        details: e.details?.map((d) => ({
          path: Array.isArray(d.path) ? "/" + d.path.join("/") : d.path,
          message: d.message,
        })),
      };
    }
    return {
      ok: false,
      code: "error",
      message: "Something went wrong. What you pasted is still here.",
    };
  }
}
