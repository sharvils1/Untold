"use server";

import { ApiError, api } from "@/lib/api/client";
import type { PublishChoices, PublishPreview, PublishState } from "@/lib/api/types";

export type PublishResult<T> =
  | { ok: true; value: T }
  | {
      ok: false;
      code: "unauthenticated" | "stale" | "invalid" | "taken" | "unavailable" | "error";
      message: string;
    };

function failure(e: unknown): PublishResult<never> {
  if (e instanceof ApiError) {
    if (e.status === 401)
      return { ok: false, code: "unauthenticated", message: "Your session has ended." };
    if (e.code === "stale_preview") return { ok: false, code: "stale", message: e.message };
    if (e.code === "handle_taken") return { ok: false, code: "taken", message: e.message };
    if (e.status === 422 || e.status === 409)
      return { ok: false, code: "invalid", message: e.message };
    if (e.code === "api_unreachable" || e.status === 503) {
      return {
        ok: false,
        code: "unavailable",
        message: "The mirror cannot be reached. Nothing changed.",
      };
    }
  }
  return { ok: false, code: "error", message: "Something went wrong. Nothing changed." };
}

async function run<T>(work: () => Promise<T>): Promise<PublishResult<T>> {
  try {
    return { ok: true, value: await work() };
  } catch (e) {
    return failure(e);
  }
}

export async function setHandleAction(handle: string) {
  return run<PublishState>(() => api.setHandle(handle));
}
export async function previewAction(choices: PublishChoices) {
  return run<PublishPreview>(() => api.previewPublic(choices));
}
export async function publishAction(choices: PublishChoices, hash: string) {
  return run<PublishState>(() => api.publishProfile(choices, hash));
}
export async function unpublishAction() {
  return run<PublishState>(() => api.unpublishProfile());
}
