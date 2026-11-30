"use server";

import { ApiError, api } from "@/lib/api/client";
import type { CircleInput } from "@/lib/api/types";

export type SocialResult =
  { ok: true; state?: string; id?: string } | { ok: false; code: string; message: string };

/** The API's messages are written for people and never contain internals, so they are shown as is. */
async function run(work: () => Promise<{ state?: string; id?: string | null } | unknown>) {
  try {
    const value = (await work()) as { state?: string; id?: string | null } | undefined;
    return { ok: true, state: value?.state, id: value?.id ?? undefined } as SocialResult;
  } catch (e) {
    if (e instanceof ApiError) {
      if (e.status === 401) {
        return { ok: false, code: "unauthenticated", message: "Your session has ended." } as const;
      }
      if (e.code === "api_unreachable" || e.status === 503) {
        return {
          ok: false,
          code: "unavailable",
          message: "The mirror cannot be reached. Nothing changed.",
        } as const;
      }
      if (e.status < 500) return { ok: false, code: e.code, message: e.message } as const;
    }
    return { ok: false, code: "error", message: "Something went wrong. Nothing changed." } as const;
  }
}

export async function followAction(handle: string) {
  return run(() => api.follow(handle));
}
export async function unfollowAction(handle: string) {
  return run(() => api.unfollow(handle));
}
export async function connectAction(handle: string) {
  return run(() => api.connect(handle));
}
export async function answerConnectionAction(id: string, accept: boolean) {
  return run(() => api.answerConnection(id, accept));
}
export async function endConnectionAction(id: string) {
  return run(() => api.endConnection(id));
}
export async function blockAction(handle: string) {
  return run(() => api.block(handle));
}
export async function unblockAction(id: string) {
  return run(() => api.unblock(id));
}
export async function markReadAction() {
  return run(() => api.markNotificationsRead());
}
export async function createCircleAction(body: CircleInput) {
  return run(() => api.createCircle(body));
}
export async function updateCircleAction(id: string, body: CircleInput) {
  return run(() => api.updateCircle(id, body));
}
export async function deleteCircleAction(id: string) {
  return run(() => api.deleteCircle(id));
}
export async function joinCircleAction(id: string) {
  return run(() => api.joinCircle(id));
}
export async function leaveCircleAction(id: string) {
  return run(() => api.leaveCircle(id));
}
export async function answerCircleRequestAction(id: string, approve: boolean) {
  return run(() => api.answerCircleRequest(id, approve));
}
export async function removeCircleMemberAction(id: string, ban: boolean) {
  return run(() => api.removeCircleMember(id, ban));
}
export async function setCircleRoleAction(id: string, role: "moderator" | "member") {
  return run(() => api.setCircleRole(id, role));
}
