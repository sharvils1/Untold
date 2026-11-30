"use client";

import { Button, Input, Text } from "@untold/ui";
import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";
import { socialCopy as copy } from "@/copy/social";
import type { CircleInput } from "@/lib/api/types";

type Result = { ok: true; id?: string } | { ok: false; code: string; message: string };

/** Create or edit a Circle. The API checks everything again; this only keeps the form honest. */
export function CircleForm({
  initial,
  action,
  submitLabel,
  goTo,
}: {
  initial?: CircleInput;
  action: (body: CircleInput) => Promise<Result>;
  submitLabel: string;
  /** After creating, open the new Circle. */
  goTo?: boolean;
}) {
  const router = useRouter();
  const [name, setName] = useState(initial?.name ?? "");
  const [description, setDescription] = useState(initial?.description ?? "");
  const [visibility, setVisibility] = useState<CircleInput["visibility"]>(
    initial?.visibility ?? "public",
  );
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [pending, start] = useTransition();

  function submit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSaved(false);
    start(async () => {
      const r = await action({
        name: name.trim(),
        description: description.trim() || null,
        visibility,
      });
      if (!r.ok) return setError(r.message);
      setSaved(true);
      if (goTo && r.id) {
        router.push(`/app/circles/${r.id}`);
        return;
      }
      if (!initial) {
        setName("");
        setDescription("");
      }
      router.refresh();
    });
  }

  return (
    <form onSubmit={submit} className="grid max-w-xl gap-4" aria-label={submitLabel}>
      <Input
        label={copy.circles.form.name}
        hint={copy.circles.form.nameHint}
        value={name}
        onChange={(e) => setName(e.target.value)}
        minLength={3}
        maxLength={48}
        required
        autoComplete="off"
      />
      <Input
        label={copy.circles.form.description}
        hint={copy.circles.form.descriptionHint}
        value={description}
        onChange={(e) => setDescription(e.target.value)}
        maxLength={240}
        autoComplete="off"
      />
      <fieldset className="grid gap-2">
        <legend className="text-sm font-medium text-text">{copy.circles.form.visibility}</legend>
        {(["public", "private"] as const).map((v) => (
          <label
            key={v}
            className="flex min-h-11 items-center gap-3 rounded-card border border-border bg-surface px-3"
          >
            <input
              type="radio"
              name="visibility"
              value={v}
              checked={visibility === v}
              onChange={() => setVisibility(v)}
              className="size-5 accent-[var(--accent)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
            />
            <span>{copy.circles.form[v]}</span>
          </label>
        ))}
      </fieldset>
      <Text size="small" tone="muted">
        {copy.circles.form.topicNote}
      </Text>
      <div className="flex items-center gap-3">
        <Button type="submit" disabled={pending || name.trim().length < 3}>
          {submitLabel}
        </Button>
        {saved && !goTo ? (
          <span role="status" className="text-sm text-accent-strong">
            Saved.
          </span>
        ) : null}
      </div>
      {error ? (
        <p role="alert" className="text-sm text-danger">
          {error}
        </p>
      ) : null}
    </form>
  );
}
