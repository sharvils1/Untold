"use server";

import type { SaveResult } from "@/components/onboarding/OnboardingExperience";
import { ApiError, api } from "@/lib/api/client";
import type { ProfileInput } from "@/lib/api/types";
import { validateIntro, validateName } from "@/lib/profile/validation";

/**
 * Saves onboarding for the signed-in user. The input carries no user id: the API derives the owner
 * from the session token. Input is re-validated here and again by the API.
 */
export async function saveProfileAction(input: ProfileInput): Promise<SaveResult> {
  const name = validateName(String(input?.display_name ?? ""));
  if (name) {
    return { ok: false, code: "invalid", message: name, fieldErrors: { display_name: name } };
  }
  const intro = validateIntro(String(input?.introduction ?? ""));
  if (intro) {
    return { ok: false, code: "invalid", message: intro, fieldErrors: { introduction: intro } };
  }
  try {
    await api.saveProfile({
      display_name: input.display_name,
      introduction: input.introduction,
      interests: Array.isArray(input.interests) ? input.interests : [],
    });
    return { ok: true };
  } catch (e) {
    if (e instanceof ApiError) {
      if (e.status === 401 || e.code === "unauthenticated") {
        return { ok: false, code: "unauthenticated", message: "Your session has ended." };
      }
      if (e.status === 422) {
        const paths = (e.details ?? []).map((d) => String(d.path[d.path.length - 1]));
        return {
          ok: false,
          code: "invalid",
          message: "The mirror could not accept those answers. Check them and try again.",
          fieldErrors: paths.includes("display_name")
            ? { display_name: "Check this name and try again." }
            : paths.includes("introduction")
              ? { introduction: "Check this introduction and try again." }
              : undefined,
        };
      }
      if (e.code === "api_unreachable" || e.status === 503) {
        return {
          ok: false,
          code: "unavailable",
          message:
            "The mirror cannot be reached right now. Your answers are still here. Try again.",
        };
      }
    }
    return {
      ok: false,
      code: "error",
      message: "Something went wrong. Your answers are still here.",
    };
  }
}
