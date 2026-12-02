"use client";

import { Button, Heading, Text } from "@untold/ui";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import type { AiResult } from "@/app/app/studio/ai-actions";
import { aiCopy } from "@/copy/ai";
import type { Avatar, AvatarList, AvatarPreview, AvatarSpec } from "@/lib/api/types";
import {
  APPARENT_AGES,
  APPEARANCE_NOTE_MAX,
  ARCHETYPES,
  GENDER_PRESENTATIONS,
  MODES,
  MOODS,
  MOTIFS,
  PALETTES,
} from "@/lib/studio/avatar-vocab";

const copy = aiCopy.avatars;

export interface AvatarActions {
  preview: (spec: AvatarSpec) => Promise<AiResult<AvatarPreview>>;
  start: (form: FormData) => Promise<AiResult<Avatar>>;
  poll: (id: string) => Promise<AiResult<Avatar>>;
  select: (id: string) => Promise<AiResult<Avatar>>;
  remove: (id: string) => Promise<AiResult<{ deleted: boolean }>>;
}

export interface AvatarStudioProps {
  initial: AvatarList;
  available: boolean;
  actions: AvatarActions;
  /** Starting choices, for example taken from a card's look. Closed values only. */
  defaults?: Partial<AvatarSpec>;
  /** Polling interval in milliseconds. */
  pollMs?: number;
}

const selectClass =
  "min-h-11 rounded-card border border-border-strong bg-bg-deep px-3 text-text focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent";

type Step = "form" | "preview" | "sending";
type Notice = { tone: "ok" | "error"; text: string };

function message(code: string, fallback: string): string {
  return (copy.errors as Record<string, string>)[code] ?? fallback ?? copy.errors.generic;
}

/** A short, plain-language line of the user's own choices. */
function summarize(s: AvatarSpec): string {
  const parts: string[] = [s.mode === "photo" ? copy.summaryPhoto : copy.modes[s.mode]];
  if (s.mode !== "photo") parts.push(s.archetype);
  parts.push(s.palette, s.motif, s.mood);
  if (s.mode !== "abstract") {
    const g = s.gender_presentation ?? "no_preference";
    const a = s.apparent_age ?? "no_preference";
    if (g === "custom" && s.appearance_note) parts.push(s.appearance_note);
    else if (g !== "no_preference") parts.push(copy.genders[g as keyof typeof copy.genders] ?? g);
    if (a !== "no_preference") parts.push(copy.ages[a as keyof typeof copy.ages] ?? a);
  }
  return parts.join(", ");
}

export function AvatarStudio({
  initial,
  available,
  actions,
  defaults,
  pollMs = 2000,
}: AvatarStudioProps) {
  const router = useRouter();
  const [avatars, setAvatars] = useState<Avatar[]>(initial.avatars);
  const [spec, setSpec] = useState<AvatarSpec>({
    mode: "archetype",
    archetype: "keeper",
    palette: "ink",
    motif: "lantern",
    mood: "calm",
    gender_presentation: "no_preference",
    apparent_age: "no_preference",
    ...defaults,
  });
  const [photo, setPhoto] = useState<File | null>(null);
  const [consent, setConsent] = useState(false);
  const [step, setStep] = useState<Step>("form");
  const [preview, setPreview] = useState<AvatarPreview | null>(null);
  const [notice, setNotice] = useState<Notice | null>(null);
  const [busy, setBusy] = useState(false);
  const [confirming, setConfirming] = useState<string | null>(null);
  const [elapsed, setElapsed] = useState(0);

  const pending = avatars.find((a) => a.status === "pending");
  const kept = avatars.filter((a) => a.status !== "failed").length;
  const full = kept >= initial.max_avatars;

  useEffect(() => {
    if (!pending) return;
    const started = new Date(pending.created_at).getTime();
    const tick = setInterval(async () => {
      setElapsed(Math.max(0, Math.round((Date.now() - started) / 1000)));
      try {
        const r = await actions.poll(pending.id);
        if (r.ok && r.data.status !== "pending") {
          setAvatars((list) => list.map((a) => (a.id === r.data.id ? r.data : a)));
          if (r.data.status === "failed") {
            setNotice({
              tone: "error",
              text: r.data.error_message ?? message(r.data.error_code ?? "", ""),
            });
          }
        } else if (!r.ok && r.unauthenticated) {
          router.replace("/sign-in?next=/app/studio/avatars");
        }
      } catch {
        // The next tick tries again; the picture is still being made on the server.
      }
    }, pollMs);
    return () => clearInterval(tick);
  }, [pending?.id, pollMs]); // eslint-disable-line react-hooks/exhaustive-deps

  function fail(r: Extract<AiResult<unknown>, { ok: false }>) {
    if (r.unauthenticated) {
      router.replace("/sign-in?next=/app/studio/avatars");
      return;
    }
    setNotice({ tone: "error", text: message(r.code, r.message) });
    if (r.code === "generation_in_progress") router.refresh();
  }

  function update<K extends keyof AvatarSpec>(key: K, value: AvatarSpec[K]) {
    setSpec((s) => ({ ...s, [key]: value }));
    setPreview(null);
  }

  async function show() {
    setNotice(null);
    if (spec.mode === "photo" && !photo) {
      setNotice({ tone: "error", text: copy.errors.photo_required });
      return;
    }
    setBusy(true);
    try {
      const { appearance_note: note, ...rest } = spec;
      const r = await actions.preview(
        spec.gender_presentation === "custom" ? { ...rest, appearance_note: note ?? "" } : rest,
      );
      if (r.ok) {
        setPreview(r.data);
        setStep("preview");
      } else fail(r);
    } catch {
      setNotice({ tone: "error", text: copy.errors.generic });
    } finally {
      setBusy(false);
    }
  }

  async function make() {
    if (!preview) return;
    if (preview.sends_photo && !consent) {
      setNotice({ tone: "error", text: copy.errors.consent_required });
      return;
    }
    const form = new FormData();
    for (const [k, v] of Object.entries(spec)) {
      if (v === undefined || (k === "appearance_note" && spec.gender_presentation !== "custom")) {
        continue;
      }
      form.set(k, v);
    }
    form.set("prompt_hash", preview.prompt_hash);
    if (preview.sends_photo && preview.consent && photo) {
      form.set("photo_consent", "true");
      form.set("consent_version", preview.consent.version);
      form.set("photo_file", photo);
    }
    setStep("sending");
    setNotice(null);
    try {
      const r = await actions.start(form);
      if (r.ok) {
        setAvatars((list) => [r.data, ...list]);
        setPhoto(null);
        setConsent(false);
        setPreview(null);
        setStep("form");
      } else {
        fail(r);
        setStep("preview");
      }
    } catch {
      setNotice({ tone: "error", text: copy.errors.generic });
      setStep("preview");
    }
  }

  async function select(id: string) {
    setNotice(null);
    const r = await actions.select(id);
    if (r.ok) setAvatars((list) => list.map((a) => ({ ...a, selected: a.id === r.data.id })));
    else fail(r);
  }

  async function remove(id: string) {
    setNotice(null);
    const r = await actions.remove(id);
    setConfirming(null);
    if (r.ok) setAvatars((list) => list.filter((a) => a.id !== id));
    else fail(r);
  }

  function again(a: Avatar) {
    setSpec(a.spec);
    setPreview(null);
    setStep("form");
    setNotice(null);
    document.getElementById("avatar-create")?.scrollIntoView?.();
  }

  const photoMode = spec.mode === "photo";

  return (
    <div className="grid gap-12">
      {available ? (
        <section aria-labelledby="avatar-create" className="grid max-w-2xl gap-4">
          <Heading as="h2" size="heading" id="avatar-create">
            {copy.createTitle}
          </Heading>

          {pending || step === "sending" ? (
            <div role="status" className="rounded-card border border-border-strong bg-surface p-4">
              <Text className="font-medium">{copy.pending}</Text>
              <Text size="small" tone="muted">
                {copy.pendingHelp} {elapsed > 0 ? `${elapsed}s so far.` : ""}
              </Text>
            </div>
          ) : full ? (
            <Text tone="muted" size="small">
              {copy.limit}
            </Text>
          ) : step === "preview" && preview ? (
            <div className="grid gap-4" role="group" aria-labelledby="avatar-send">
              <Heading as="h3" size="subheading" id="avatar-send">
                {copy.sendTitle}
              </Heading>
              <div className="rounded-card border border-border bg-surface p-3">
                <Text size="small" tone="muted">
                  {copy.summaryLabel}
                </Text>
                <Text size="small">{summarize(preview.spec)}</Text>
                <details className="mt-2">
                  <summary className="inline-flex min-h-11 cursor-pointer items-center text-sm text-accent underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent">
                    {copy.exactLabel}
                  </summary>
                  <Text size="small" className="mt-2 whitespace-pre-wrap">
                    {preview.prompt}
                  </Text>
                </details>
              </div>
              <Text size="small" tone="muted">
                {preview.provider}, {preview.model}, {preview.size}, {preview.quality} quality.{" "}
                {copy.quota(preview.quota.hour?.left ?? null, preview.quota.day?.left ?? null)}
              </Text>
              {preview.sends_photo && preview.consent ? (
                <div className="grid gap-2">
                  <Text size="small">
                    Your photo ({photo?.name}) is sent with it, once, with its metadata removed.
                  </Text>
                  <label className="flex items-start gap-3 text-text">
                    <input
                      type="checkbox"
                      checked={consent}
                      onChange={(e) => setConsent(e.target.checked)}
                      className="mt-1 size-5 accent-[var(--accent)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
                    />
                    <span>
                      {preview.consent.text} <span className="sr-only">{copy.consent}</span>
                    </span>
                  </label>
                </div>
              ) : (
                <Text size="small" tone="muted">
                  {copy.noIdentity}
                </Text>
              )}
              <div className="flex flex-wrap gap-3">
                <Button onClick={() => void make()}>{copy.make}</Button>
                <Button variant="ghost" onClick={() => setStep("form")}>
                  {copy.back2}
                </Button>
              </div>
            </div>
          ) : (
            <form
              aria-label={copy.createTitle}
              noValidate
              onSubmit={(e) => {
                e.preventDefault();
                void show();
              }}
              className="grid gap-4"
            >
              <fieldset className="grid gap-2">
                <legend className="mb-1 text-sm font-medium text-text">{copy.mode}</legend>
                {MODES.map((m) => (
                  <label key={m} className="flex min-h-11 items-center gap-3 text-text">
                    <input
                      type="radio"
                      name="avatar-mode"
                      checked={spec.mode === m}
                      onChange={() => update("mode", m)}
                      className="size-5 accent-[var(--accent)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
                    />
                    {copy.modes[m]}
                  </label>
                ))}
              </fieldset>
              <div className="grid gap-3 sm:grid-cols-2">
                {(
                  [
                    ["archetype", copy.archetype, ARCHETYPES],
                    ["palette", copy.palette, PALETTES],
                    ["motif", copy.motif, MOTIFS],
                    ["mood", copy.mood, MOODS],
                  ] as const
                ).map(([key, label, options]) => (
                  <div key={key} className="flex flex-col gap-1.5">
                    <label htmlFor={`av-${key}`} className="text-sm text-muted">
                      {label}
                    </label>
                    <select
                      id={`av-${key}`}
                      value={spec[key]}
                      onChange={(e) => update(key, e.target.value)}
                      className={selectClass}
                    >
                      {options.map((o) => (
                        <option key={o} value={o}>
                          {o}
                        </option>
                      ))}
                    </select>
                  </div>
                ))}
              </div>
              {spec.mode !== "abstract" ? (
                <div className="grid gap-3 sm:grid-cols-2">
                  <p className="text-sm text-muted sm:col-span-2">{copy.appearanceHelp}</p>
                  <div className="flex flex-col gap-1.5">
                    <label htmlFor="av-gender" className="text-sm text-muted">
                      {copy.gender}
                    </label>
                    <select
                      id="av-gender"
                      value={spec.gender_presentation ?? "no_preference"}
                      onChange={(e) => update("gender_presentation", e.target.value)}
                      className={selectClass}
                    >
                      {GENDER_PRESENTATIONS.map((o) => (
                        <option key={o} value={o}>
                          {copy.genders[o]}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div className="flex flex-col gap-1.5">
                    <label htmlFor="av-age" className="text-sm text-muted">
                      {copy.age}
                    </label>
                    <select
                      id="av-age"
                      value={spec.apparent_age ?? "no_preference"}
                      onChange={(e) => update("apparent_age", e.target.value)}
                      className={selectClass}
                    >
                      {APPARENT_AGES.map((o) => (
                        <option key={o} value={o}>
                          {copy.ages[o]}
                        </option>
                      ))}
                    </select>
                  </div>
                  {spec.gender_presentation === "custom" ? (
                    <div className="flex flex-col gap-1.5 sm:col-span-2">
                      <label htmlFor="av-note" className="text-sm text-muted">
                        {copy.note}
                      </label>
                      <input
                        id="av-note"
                        type="text"
                        maxLength={APPEARANCE_NOTE_MAX}
                        value={spec.appearance_note ?? ""}
                        onChange={(e) => update("appearance_note", e.target.value)}
                        className={selectClass}
                      />
                      <p className="text-xs text-muted">{copy.noteHelp}</p>
                    </div>
                  ) : null}
                </div>
              ) : null}
              {photoMode ? (
                <div className="flex flex-col gap-1.5">
                  <label htmlFor="av-photo" className="text-sm font-medium text-text">
                    {copy.photo}
                  </label>
                  <input
                    id="av-photo"
                    type="file"
                    accept="image/png,image/jpeg,image/webp"
                    onChange={(e) => setPhoto(e.target.files?.[0] ?? null)}
                    className="min-h-11 text-text focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
                  />
                  <Text size="small" tone="muted">
                    {copy.photoHelp}
                  </Text>
                </div>
              ) : null}
              <div>
                <Button type="submit" disabled={busy}>
                  {copy.show}
                </Button>
              </div>
            </form>
          )}
        </section>
      ) : (
        <Text tone="muted" role="note">
          {copy.unavailable}
        </Text>
      )}

      {notice ? (
        <Text
          role={notice.tone === "error" ? "alert" : "status"}
          className={notice.tone === "error" ? "text-danger" : undefined}
        >
          {notice.text}
        </Text>
      ) : null}

      <section aria-labelledby="avatar-gallery" className="grid gap-4">
        <Heading as="h2" size="heading" id="avatar-gallery">
          {copy.gallery}
        </Heading>
        {avatars.length === 0 ? (
          <Text tone="muted">{copy.empty}</Text>
        ) : (
          <ul className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {avatars.map((a) => (
              <li
                key={a.id}
                className="grid content-start gap-3 rounded-card border border-border bg-surface p-4"
              >
                {a.status === "succeeded" && a.has_image ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={`/app/studio/avatars/${a.id}/image`}
                    alt={`Avatar: ${a.spec.mode === "photo" ? "your photo, redrawn" : a.spec.archetype}, ${a.spec.mood}`}
                    className="aspect-square w-full rounded-card object-cover"
                  />
                ) : (
                  <div
                    className="flex aspect-square w-full items-center justify-center rounded-card border border-dashed border-border-strong p-3 text-center"
                    role={a.status === "failed" ? "alert" : "status"}
                  >
                    <Text size="small">
                      {a.status === "pending"
                        ? copy.pending
                        : (a.error_message ?? copy.errors.generic)}
                    </Text>
                  </div>
                )}
                <Text size="small" tone="muted">
                  {a.spec.mode === "photo" ? copy.modes.photo : a.spec.archetype}, {a.spec.palette},{" "}
                  {a.spec.motif}, {a.spec.mood}
                  {a.selected ? ` · ${copy.selected}` : ""}
                </Text>
                <Text size="small" tone="muted">
                  {copy.private}
                </Text>
                <div className="flex flex-wrap gap-2">
                  {a.status === "succeeded" && !a.selected ? (
                    <Button variant="secondary" onClick={() => void select(a.id)}>
                      {copy.select}
                    </Button>
                  ) : null}
                  {a.status !== "pending" && available && (a.can_regenerate || a.used_photo) ? (
                    <Button variant="ghost" onClick={() => again(a)}>
                      {a.status === "failed" ? copy.retry : copy.regenerate}
                    </Button>
                  ) : null}
                  {a.status !== "pending" ? (
                    confirming === a.id ? (
                      <>
                        <Button variant="secondary" onClick={() => void remove(a.id)}>
                          {copy.confirmRemove}
                        </Button>
                        <Button variant="ghost" onClick={() => setConfirming(null)}>
                          {copy.keep}
                        </Button>
                      </>
                    ) : (
                      <Button variant="ghost" onClick={() => setConfirming(a.id)}>
                        {a.status === "failed" ? copy.dismiss : copy.remove}
                      </Button>
                    )
                  ) : null}
                </div>
                {a.used_photo && a.status === "succeeded" ? (
                  <Text size="small" tone="muted">
                    {copy.regenerateHint}
                  </Text>
                ) : null}
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
