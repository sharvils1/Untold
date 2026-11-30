"use client";

import { Button, Heading, Input, Text } from "@untold/ui";
import Link from "next/link";
import { useState, useTransition } from "react";
import { PublicProfileView } from "@/components/public/PublicProfileView";
import { publishCopy as copy } from "@/copy/public";
import type { PublishChoices, PublishPreview, PublishState } from "@/lib/api/types";

type Result<T> = { ok: true; value: T } | { ok: false; code: string; message: string };

export interface PublishActions {
  setHandle: (handle: string) => Promise<Result<PublishState>>;
  preview: (choices: PublishChoices) => Promise<Result<PublishPreview>>;
  publish: (choices: PublishChoices, hash: string) => Promise<Result<PublishState>>;
  unpublish: () => Promise<Result<PublishState>>;
}

const box =
  "mt-0.5 size-5 shrink-0 accent-[var(--accent)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent";
const row = "flex min-h-11 items-start gap-3 rounded-card border border-border bg-surface p-3";

/** Handle, choices, exact preview, explicit confirmation. Every control here does something. */
export function PublishStudio({
  state: initial,
  actions,
}: {
  state: PublishState;
  actions: PublishActions;
}) {
  const [state, setState] = useState(initial);
  const [choices, setChoices] = useState<PublishChoices>(initial.choices);
  const [handle, setHandle] = useState(initial.handle ?? "");
  const [preview, setPreview] = useState<PublishPreview | null>(null);
  const [confirmed, setConfirmed] = useState(false);
  const [message, setMessage] = useState<{ tone: "ok" | "error"; text: string } | null>(null);
  const [pending, start] = useTransition();

  const change = (next: Partial<PublishChoices>) => {
    setChoices((c) => ({ ...c, ...next }));
    setPreview(null); // a preview belongs to the exact choices it was made for
    setConfirmed(false);
    setMessage(null);
  };
  const toggleCard = (id: string, on: boolean) =>
    change({
      card_ids: on
        ? [...choices.card_ids, id].slice(0, state.max_cards)
        : choices.card_ids.filter((c) => c !== id),
    });

  const fail = (text: string) => setMessage({ tone: "error", text });

  function saveHandle(e: React.FormEvent) {
    e.preventDefault();
    start(async () => {
      const r = await actions.setHandle(handle.trim());
      if (!r.ok) return fail(r.message);
      setState(r.value);
      setMessage({
        tone: "ok",
        text: `Your address is /u/${r.value.handle}. Nothing is public yet.`,
      });
    });
  }
  function showPreview() {
    start(async () => {
      const r = await actions.preview(choices);
      if (!r.ok) return fail(r.message);
      setPreview(r.value);
      setConfirmed(false);
      setMessage(null);
    });
  }
  function publish() {
    if (!preview) return;
    start(async () => {
      const r = await actions.publish(choices, preview.preview_hash);
      if (!r.ok) {
        if (r.code === "stale") setPreview(null);
        return fail(r.message);
      }
      setState(r.value);
      setChoices(r.value.choices);
      setPreview(null);
      setConfirmed(false);
      setMessage({ tone: "ok", text: "Your page is public." });
    });
  }
  function unpublish() {
    start(async () => {
      const r = await actions.unpublish();
      if (!r.ok) return fail(r.message);
      setState(r.value);
      setMessage({
        tone: "ok",
        text: "Your page is no longer public. It disappears on the next visit.",
      });
    });
  }

  const hasHandle = Boolean(state.handle);
  return (
    <div className="grid gap-8">
      <div aria-live="polite" role="status" className="min-h-6">
        {message ? (
          <Text className={message.tone === "error" ? "text-danger" : "text-accent-strong"}>
            {message.text}
          </Text>
        ) : null}
      </div>

      {state.published && state.url_path ? (
        <div className="rounded-card border border-accent bg-surface-raised p-4">
          <Heading as="h2" size="subheading">
            Your page is public
          </Heading>
          <Text className="mt-1">
            <Link
              href={state.url_path}
              className="text-accent underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
            >
              {state.url_path}
            </Link>
          </Text>
          <Button variant="secondary" className="mt-3" disabled={pending} onClick={unpublish}>
            {copy.unpublish}
          </Button>
        </div>
      ) : null}

      <form onSubmit={saveHandle} className="grid max-w-xl items-end gap-3 sm:grid-cols-[1fr_auto]">
        <Input
          label={copy.handle.legend}
          hint={state.published ? copy.handle.lockedHelp : copy.handle.help}
          name="handle"
          value={handle}
          onChange={(e) => setHandle(e.target.value)}
          disabled={state.published}
          autoComplete="off"
          autoCapitalize="none"
          spellCheck={false}
          maxLength={24}
        />
        <Button type="submit" disabled={pending || state.published || !handle.trim()}>
          {copy.handle.save}
        </Button>
      </form>

      {hasHandle ? (
        <div className="grid gap-8">
          <fieldset className="grid gap-3">
            <legend className="font-display text-xl text-text">{copy.fields.legend}</legend>
            <label className={row}>
              <input
                type="checkbox"
                className={box}
                checked={choices.show_display_name}
                disabled={!state.display_name}
                onChange={(e) => change({ show_display_name: e.target.checked })}
              />
              <span>
                {copy.fields.name}
                <span className="block text-sm text-muted">
                  {state.display_name ?? "You have not set one."}
                </span>
              </span>
            </label>
            <label className={row}>
              <input
                type="checkbox"
                className={box}
                checked={choices.show_introduction}
                disabled={!state.has_introduction}
                onChange={(e) => change({ show_introduction: e.target.checked })}
              />
              <span>
                {copy.fields.intro}
                {!state.has_introduction ? (
                  <span className="block text-sm text-muted">You have not written one.</span>
                ) : null}
              </span>
            </label>
            <label className={row}>
              <input
                type="checkbox"
                className={box}
                checked={choices.show_interests}
                disabled={state.interest_count === 0}
                onChange={(e) => change({ show_interests: e.target.checked })}
              />
              <span>
                {copy.fields.interests}
                <span className="block text-sm text-muted">{state.interest_count} chosen</span>
              </span>
            </label>
          </fieldset>

          <section aria-labelledby="attrs-title" className="grid gap-2">
            <Heading as="h2" size="subheading" id="attrs-title">
              {copy.attributes.legend}
            </Heading>
            <Text size="small" tone="muted">
              {copy.attributes.body}
            </Text>
            <Link
              href="/app/identity"
              className="inline-flex min-h-11 items-center text-accent underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
            >
              {copy.attributes.link}
            </Link>
          </section>

          <fieldset className="grid gap-3">
            <legend className="font-display text-xl text-text">{copy.cards.legend}</legend>
            {state.cards.length === 0 ? (
              <Text tone="muted">{copy.cards.none}</Text>
            ) : (
              <>
                <Text size="small" tone="muted">
                  {copy.cards.max(state.max_cards)}
                </Text>
                {state.cards.map((c) => {
                  const on = choices.card_ids.includes(c.id);
                  return (
                    <label key={c.id} className={row}>
                      <input
                        type="checkbox"
                        className={box}
                        checked={on}
                        disabled={
                          !c.publishable || (!on && choices.card_ids.length >= state.max_cards)
                        }
                        onChange={(e) => toggleCard(c.id, e.target.checked)}
                      />
                      <span>
                        {c.title}
                        {!c.publishable ? (
                          <span className="block text-sm text-muted">
                            Not shareable yet: make these public first:{" "}
                            {c.blocked_labels.join(", ") || "its statements"}.
                          </span>
                        ) : null}
                      </span>
                    </label>
                  );
                })}
              </>
            )}
          </fieldset>

          <fieldset className="grid gap-3">
            <legend className="font-display text-xl text-text">{copy.avatar.legend}</legend>
            <Text size="small" tone="muted">
              {copy.avatar.help}
            </Text>
            <div className="flex flex-wrap gap-3">
              <label className={`${row} items-center`}>
                <input
                  type="radio"
                  name="avatar"
                  className={box}
                  checked={choices.avatar_id === null}
                  onChange={() => change({ avatar_id: null })}
                />
                <span>{copy.avatar.none}</span>
              </label>
              {state.avatars.map((a, i) => (
                <label key={a.id} className={`${row} items-center`}>
                  <input
                    type="radio"
                    name="avatar"
                    className={box}
                    checked={choices.avatar_id === a.id}
                    onChange={() => change({ avatar_id: a.id })}
                  />
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={`/app/studio/avatars/${a.id}/image`}
                    alt={`Portrait ${i + 1}${a.selected ? " (selected in the studio)" : ""}`}
                    width={64}
                    height={64}
                    className="size-16 rounded-card object-cover"
                  />
                </label>
              ))}
            </div>
          </fieldset>

          <div>
            <Button variant="secondary" disabled={pending} onClick={showPreview}>
              {copy.preview}
            </Button>
          </div>

          {preview ? (
            <section aria-labelledby="preview-title" className="grid gap-4">
              <Heading as="h2" size="heading" id="preview-title">
                Preview
              </Heading>
              <Text size="small" tone="muted">
                This is exactly what a visitor receives. {preview.withheld.attributes} of your
                statements and {preview.withheld.cards} of your cards stay private.
              </Text>
              {preview.notes.includes("introduction_withheld") ? (
                <Text size="small" className="text-accent-2">
                  Your introduction mentions a sensitive topic, so it is left out.
                </Text>
              ) : null}
              {preview.blocked_cards.length > 0 ? (
                <Text size="small" className="text-danger">
                  Some chosen cards cannot be shown. Make their statements public or choose others.
                </Text>
              ) : null}
              {preview.avatar_unavailable ? (
                <Text size="small" className="text-danger">
                  The chosen portrait is no longer available.
                </Text>
              ) : null}
              {preview.empty ? (
                <Text className="text-danger">There is nothing on the page to show yet.</Text>
              ) : null}
              <div className="overflow-hidden rounded-card border border-border-strong bg-bg-deep">
                <PublicProfileView
                  profile={preview.body}
                  avatarSrc={
                    choices.avatar_id ? `/app/studio/avatars/${choices.avatar_id}/image` : undefined
                  }
                  preview
                />
              </div>
              <label className={row}>
                <input
                  type="checkbox"
                  className={box}
                  checked={confirmed}
                  disabled={!preview.can_publish}
                  onChange={(e) => setConfirmed(e.target.checked)}
                />
                <span>{copy.confirm}</span>
              </label>
              <div>
                <Button disabled={pending || !confirmed || !preview.can_publish} onClick={publish}>
                  {state.published ? copy.update : copy.publish}
                </Button>
              </div>
            </section>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
