"use client";

import { COMPOSITIONS, MOTIFS, PALETTES } from "@untold/card-renderer";
import { Button, Heading, Input, Text } from "@untold/ui";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import type { StudioActionResult } from "@/app/app/studio/actions";
import type { CardEdit, CardRecord, CardRegenerate } from "@/lib/api/types";

export interface CardControlsProps {
  card: CardRecord;
  /** The identity revision the page was rendered at. */
  identityRevision: number;
  edit: (id: string, body: CardEdit) => Promise<StudioActionResult>;
  regenerate: (id: string, body: CardRegenerate) => Promise<StudioActionResult>;
  remove: (id: string) => Promise<StudioActionResult>;
}

const selectClass =
  "min-h-11 rounded-card border border-border-strong bg-bg-deep px-3 text-text focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent";

export function CardControls({
  card,
  identityRevision,
  edit,
  regenerate,
  remove,
}: CardControlsProps) {
  const router = useRouter();
  const c = card.content;
  const [title, setTitle] = useState(c.title);
  const [description, setDescription] = useState(c.description);
  const [art, setArt] = useState({
    palette: c.art.palette,
    motif: c.art.motif,
    composition: c.art.composition,
  });
  const [kept, setKept] = useState<string[]>(c.claims.map((x) => x.attribute_id));
  const [replaceText, setReplaceText] = useState(false);
  const [confirmingDelete, setConfirmingDelete] = useState(false);
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState<{ tone: "ok" | "error"; text: string } | null>(null);
  const hasMyText = c.title_source === "user" || c.description_source === "user";

  async function send(
    work: () => Promise<StudioActionResult>,
    done: (r: Extract<StudioActionResult, { ok: true }>) => string,
  ) {
    setPending(true);
    setMessage(null);
    try {
      const result = await work();
      if (result.ok) {
        setMessage({ tone: "ok", text: done(result) });
        router.refresh();
      } else if (result.code === "unauthenticated") {
        router.replace(`/sign-in?next=/app/studio/${card.id}`);
      } else {
        setMessage({ tone: "error", text: result.message });
        if (result.code === "stale" || result.code === "not_found") router.refresh();
      }
    } catch {
      setMessage({ tone: "error", text: "The mirror could not be reached. Nothing was saved." });
    } finally {
      setPending(false);
    }
  }

  function save(event: FormEvent) {
    event.preventDefault();
    const body: CardEdit = { expected_version: card.version };
    if (title !== c.title) body.title = title;
    if (description !== c.description) body.description = description;
    const artChanges = (["palette", "motif", "composition"] as const).filter(
      (k) => art[k] !== c.art[k],
    );
    if (artChanges.length) body.art = Object.fromEntries(artChanges.map((k) => [k, art[k]]));
    if (kept.length !== c.claims.length) body.claim_ids = kept;
    if (Object.keys(body).length === 1) {
      setMessage({ tone: "error", text: "Nothing has changed yet." });
      return;
    }
    if (kept.length === 0) {
      setMessage({ tone: "error", text: "Keep at least one claim on the card." });
      return;
    }
    void send(
      () => edit(card.id, body),
      () => "Saved as a new revision.",
    );
  }

  function regen() {
    void send(
      () =>
        regenerate(card.id, {
          expected_version: card.version,
          expected_identity_revision: identityRevision,
          replace_my_text: replaceText,
        }),
      (r) =>
        r.status === "unchanged"
          ? "Nothing new: the card already matches your identity."
          : r.dropped
            ? `Regenerated. ${r.dropped} removed claim${r.dropped === 1 ? " was" : "s were"} left out.`
            : "Regenerated as a new revision.",
    );
  }

  function toggle(id: string) {
    setKept((k) => (k.includes(id) ? k.filter((x) => x !== id) : [...k, id]));
  }

  return (
    <div className="grid gap-8">
      <form onSubmit={save} noValidate aria-label="Edit this card" className="grid max-w-xl gap-4">
        <Heading as="h2" size="heading">
          Edit
        </Heading>
        <Text tone="muted" size="small">
          Your changes make a new revision. They never change your identity.
        </Text>
        <Input
          label="Title"
          value={title}
          maxLength={60}
          onChange={(e) => setTitle(e.target.value)}
        />
        <div className="flex flex-col gap-1.5">
          <label htmlFor="card-description" className="text-sm font-medium text-text">
            Description
          </label>
          <textarea
            id="card-description"
            value={description}
            maxLength={240}
            rows={3}
            onChange={(e) => setDescription(e.target.value)}
            className="rounded-card border border-border-strong bg-bg-deep p-3 text-text focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
          />
        </div>
        <fieldset className="grid gap-3 sm:grid-cols-3">
          <legend className="mb-2 text-sm font-medium text-text">Look</legend>
          {(
            [
              ["palette", "Palette", PALETTES],
              ["motif", "Motif", MOTIFS],
              ["composition", "Layout", COMPOSITIONS],
            ] as const
          ).map(([key, label, options]) => (
            <div key={key} className="flex flex-col gap-1.5">
              <label htmlFor={`art-${key}`} className="text-sm text-muted">
                {label}
              </label>
              <select
                id={`art-${key}`}
                value={art[key]}
                onChange={(e) => setArt((a) => ({ ...a, [key]: e.target.value }))}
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
        </fieldset>
        {c.claims.length > 1 ? (
          <fieldset className="grid gap-2">
            <legend className="mb-1 text-sm font-medium text-text">Claims on this card</legend>
            {c.claims.map((claim) => (
              <label
                key={claim.attribute_id}
                className="flex min-h-11 items-center gap-3 text-text"
              >
                <input
                  type="checkbox"
                  checked={kept.includes(claim.attribute_id)}
                  onChange={() => toggle(claim.attribute_id)}
                  className="size-5 accent-[var(--accent)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
                />
                {claim.label}
              </label>
            ))}
          </fieldset>
        ) : null}
        <div>
          <Button type="submit" disabled={pending}>
            Save my changes
          </Button>
        </div>
      </form>

      <section aria-labelledby="regen-title" className="grid max-w-xl gap-3">
        <Heading as="h2" size="heading" id="regen-title">
          Regenerate
        </Heading>
        <Text tone="muted" size="small">
          Rebuilds this card from your identity as it is now. The earlier revision stays in the
          history.
        </Text>
        {hasMyText ? (
          <label className="flex min-h-11 items-center gap-3 text-text">
            <input
              type="checkbox"
              checked={replaceText}
              onChange={(e) => setReplaceText(e.target.checked)}
              className="size-5 accent-[var(--accent)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
            />
            Replace the words I wrote too
          </label>
        ) : null}
        <div>
          <Button variant="secondary" onClick={regen} disabled={pending}>
            Regenerate this card
          </Button>
        </div>
      </section>

      <section aria-labelledby="delete-title" className="grid max-w-xl gap-3">
        <Heading as="h2" size="heading" id="delete-title">
          Delete
        </Heading>
        <Text tone="muted" size="small">
          Removes this card and all its revisions. Your identity is not touched.
        </Text>
        {confirmingDelete ? (
          <div className="flex flex-wrap gap-3">
            <Button
              variant="secondary"
              disabled={pending}
              onClick={() =>
                void send(
                  async () => {
                    const r = await remove(card.id);
                    if (r.ok) router.replace("/app/studio");
                    return r;
                  },
                  () => "Card deleted.",
                )
              }
            >
              Yes, delete this card
            </Button>
            <Button variant="ghost" onClick={() => setConfirmingDelete(false)}>
              Keep it
            </Button>
          </div>
        ) : (
          <div>
            <Button variant="ghost" onClick={() => setConfirmingDelete(true)}>
              Delete this card
            </Button>
          </div>
        )}
      </section>

      {message ? (
        <Text
          role={message.tone === "error" ? "alert" : "status"}
          size="small"
          className={message.tone === "error" ? "text-danger" : undefined}
        >
          {message.text}
        </Text>
      ) : null}
    </div>
  );
}
