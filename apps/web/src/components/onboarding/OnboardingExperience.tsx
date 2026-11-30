"use client";

import { Button, Card, Eyebrow, Heading, Input, MirrorFrame, Stack, Text } from "@untold/ui";
import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { onboarding } from "@/copy/haunted";
import type { Interest, ProfileInput } from "@/lib/api/types";
import {
  INTERESTS_MAX,
  INTRO_MAX,
  NAME_MAX,
  validateIntro,
  validateName,
} from "@/lib/profile/validation";

export type SaveResult =
  | { ok: true }
  | {
      ok: false;
      code: "unauthenticated" | "invalid" | "unavailable" | "error";
      message: string;
      fieldErrors?: Partial<Record<"display_name" | "introduction" | "interests", string>>;
    };

export interface OnboardingExperienceProps {
  initial: { displayName: string; introduction: string; interests: string[] };
  catalog: Interest[];
  /** True when the profile was never saved before, so completing it continues the journey. */
  firstTime: boolean;
  save: (input: ProfileInput) => Promise<SaveResult>;
}

export function OnboardingExperience({
  initial,
  catalog,
  firstTime,
  save,
}: OnboardingExperienceProps) {
  const router = useRouter();
  const [step, setStep] = useState(0);
  const [name, setName] = useState(initial.displayName);
  const [intro, setIntro] = useState(initial.introduction);
  const [picked, setPicked] = useState<string[]>(initial.interests);
  const [errors, setErrors] = useState<{ name?: string; intro?: string; interests?: string }>({});
  const [saveError, setSaveError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  const mounted = useRef(false);

  useEffect(() => {
    // Move focus to the new step's heading so keyboard and screen-reader users follow along.
    if (mounted.current) document.getElementById("step-title")?.focus();
    mounted.current = true;
  }, [step]);

  const labels = new Map(catalog.map((i) => [i.id, i.label]));
  const last = step === onboarding.steps.length - 1;
  const current = onboarding.steps[step]!;

  function validateStep(index: number): boolean {
    const next: typeof errors = {};
    if (index === 0) next.name = validateName(name) ?? undefined;
    if (index === 1) next.intro = validateIntro(intro) ?? undefined;
    setErrors(next);
    return !next.name && !next.intro;
  }

  function toggle(id: string) {
    setErrors({});
    setPicked((list) => {
      if (list.includes(id)) return list.filter((i) => i !== id);
      return list.length >= INTERESTS_MAX ? list : [...list, id];
    });
  }

  async function submit() {
    setSaving(true);
    setSaveError(null);
    try {
      const result = await save({
        display_name: name.trim(),
        introduction: intro.trim() ? intro.trim() : null,
        interests: picked,
      });
      if (result.ok) {
        router.push(firstTime ? "/app/summon" : "/app");
        router.refresh();
        return;
      }
      if (result.code === "unauthenticated") {
        router.replace("/sign-in?next=/app/onboarding");
        return;
      }
      if (result.fieldErrors?.display_name) {
        setErrors({ name: result.fieldErrors.display_name });
        setStep(0);
      } else if (result.fieldErrors?.introduction) {
        setErrors({ intro: result.fieldErrors.introduction });
        setStep(1);
      }
      setSaveError(result.message);
    } catch {
      setSaveError("The mirror could not be reached. Your answers are still here. Try again.");
    } finally {
      setSaving(false);
    }
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (!validateStep(step)) return;
    if (last) void submit();
    else setStep(step + 1);
  }

  const reflectionName = name.trim();

  return (
    <div className="grid items-start gap-10 lg:grid-cols-[1fr_20rem]">
      <div>
        <Eyebrow>{onboarding.eyebrow}</Eyebrow>
        <ol aria-label="Progress" className="mt-4 flex flex-wrap gap-2">
          {onboarding.steps.map((s, i) => (
            <li
              key={s.key}
              aria-current={i === step ? "step" : undefined}
              className={
                "rounded-pill border px-3 py-1 text-xs font-medium " +
                (i === step
                  ? "border-accent text-accent-strong"
                  : i < step
                    ? "border-border-strong text-text"
                    : "border-border text-muted")
              }
            >
              <span className="sr-only">{`Step ${i + 1} of ${onboarding.steps.length}: `}</span>
              {s.label}
            </li>
          ))}
        </ol>

        <Card tone="raised" className="mt-6">
          <form onSubmit={onSubmit} noValidate key={current.key} className="untold-rise">
            <Stack gap="lg">
              <Stack gap="sm">
                <Heading
                  as="h1"
                  size="heading"
                  tabIndex={-1}
                  id="step-title"
                  className="outline-none"
                >
                  {current.title}
                </Heading>
                <Text tone="muted">{current.lead}</Text>
              </Stack>

              {step === 0 ? (
                <Input
                  label="Display name"
                  name="display_name"
                  autoComplete="nickname"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  hint={`Up to ${NAME_MAX} characters.`}
                  error={errors.name}
                />
              ) : null}

              {step === 1 ? (
                <Input
                  label="A short introduction (optional)"
                  name="introduction"
                  value={intro}
                  onChange={(e) => setIntro(e.target.value)}
                  hint={`${intro.trim().length} of ${INTRO_MAX} characters.`}
                  error={errors.intro}
                />
              ) : null}

              {step === 2 ? (
                <fieldset>
                  <legend className="text-sm font-medium text-text">
                    Interests ({picked.length} of {INTERESTS_MAX} chosen)
                  </legend>
                  <ul className="mt-3 flex flex-wrap gap-2">
                    {catalog.map((i) => {
                      const on = picked.includes(i.id);
                      const full = !on && picked.length >= INTERESTS_MAX;
                      return (
                        <li key={i.id}>
                          <button
                            type="button"
                            aria-pressed={on}
                            disabled={full}
                            onClick={() => toggle(i.id)}
                            className={
                              "min-h-11 rounded-pill border px-4 text-sm font-medium transition-colors duration-200 " +
                              "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent " +
                              "disabled:cursor-not-allowed disabled:opacity-50 " +
                              (on
                                ? "border-accent bg-accent text-on-accent"
                                : "border-border-strong text-text hover:border-accent")
                            }
                          >
                            {i.label}
                          </button>
                        </li>
                      );
                    })}
                  </ul>
                </fieldset>
              ) : null}

              {step === 3 ? (
                <dl className="grid gap-4 text-sm">
                  <div>
                    <dt className="text-muted">Display name</dt>
                    <dd className="mt-1 text-base text-text">{reflectionName}</dd>
                  </div>
                  <div>
                    <dt className="text-muted">Introduction</dt>
                    <dd className="mt-1 text-base text-text">
                      {intro.trim() || <span className="text-muted">Left blank</span>}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-muted">Interests</dt>
                    <dd className="mt-1 text-base text-text">
                      {picked.length ? (
                        picked.map((id) => labels.get(id) ?? id).join(", ")
                      ) : (
                        <span className="text-muted">None chosen</span>
                      )}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-muted">Visibility</dt>
                    <dd className="mt-1 text-base text-text">Private. Only you can see this.</dd>
                  </div>
                </dl>
              ) : null}

              {saveError ? (
                <p
                  role="alert"
                  className="rounded-card border border-danger/60 p-3 text-sm text-danger"
                >
                  {saveError}
                </p>
              ) : null}

              <div className="flex flex-wrap items-center gap-3">
                {step > 0 ? (
                  <Button variant="secondary" onClick={() => setStep(step - 1)} disabled={saving}>
                    Back
                  </Button>
                ) : null}
                <Button type="submit" size="lg" disabled={saving} aria-busy={saving}>
                  {last ? (saving ? "Saving" : "Save and continue") : "Continue"}
                </Button>
              </div>
            </Stack>
          </form>
        </Card>
      </div>

      <aside aria-label="Your reflection so far" className="hidden lg:block">
        <MirrorFrame className="mx-auto w-full">
          <div className="flex min-h-[26rem] flex-col items-center justify-end gap-3 px-6 pb-10 pt-24 text-center">
            {reflectionName ? (
              <p className="font-display text-2xl text-text">{reflectionName}</p>
            ) : (
              <Text tone="muted" size="small">
                The glass is still empty.
              </Text>
            )}
            {intro.trim() ? (
              <Text tone="muted" size="small">
                {intro.trim()}
              </Text>
            ) : null}
            {picked.length ? (
              <Text size="small" className="text-accent-strong">
                {picked.map((id) => labels.get(id) ?? id).join(" · ")}
              </Text>
            ) : null}
          </div>
        </MirrorFrame>
      </aside>
    </div>
  );
}
