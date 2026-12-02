"use client";

import { Button, Text } from "@untold/ui";
import { useState } from "react";
import type { DeleteAccountResult } from "@/app/app/account/actions";

export const DELETE_PHRASE = "DELETE MY ACCOUNT";

export interface DeleteAccountProps {
  remove: (phrase: string) => Promise<DeleteAccountResult>;
}

/** Two-step, keyboard-operable permanent deletion of the whole account. */
export function DeleteAccount({ remove }: DeleteAccountProps) {
  const [asking, setAsking] = useState(false);
  const [phrase, setPhrase] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function confirm() {
    setPending(true);
    setError(null);
    try {
      const result = await remove(phrase);
      if (result.ok) {
        // A full navigation so no page keeps a trace of the session.
        // eslint-disable-next-line @next/next/no-location-assign-relative-destination -- deliberate hard navigation
        window.location.assign("/goodbye");
        return;
      }
      if (result.code === "unauthenticated") {
        // eslint-disable-next-line @next/next/no-location-assign-relative-destination -- deliberate hard navigation
        window.location.assign("/sign-in");
        return;
      }
      setError(result.message);
    } catch {
      setError("The mirror could not be reached. Nothing was deleted.");
    } finally {
      setPending(false);
    }
  }

  if (!asking) {
    return (
      <Button variant="secondary" onClick={() => setAsking(true)}>
        Delete my account…
      </Button>
    );
  }
  return (
    <form
      aria-label="Delete my account"
      className="grid gap-3 rounded-card border border-danger/60 p-4"
      onSubmit={(e) => {
        e.preventDefault();
        if (phrase === DELETE_PHRASE && !pending) void confirm();
      }}
      onKeyDown={(e) => {
        if (e.key === "Escape" && !pending) {
          setAsking(false);
          setPhrase("");
          setError(null);
        }
      }}
    >
      <Text size="small">
        This permanently deletes your account and everything attached to it: your identity,
        evidence, cards, pictures, public page and handle, connections, follows and the Circles you
        own. It cannot be undone and nobody can recover it for you.
      </Text>
      <label className="grid gap-1 text-sm">
        <span>
          Type <strong>{DELETE_PHRASE}</strong> to confirm
        </span>
        <input
          value={phrase}
          onChange={(e) => setPhrase(e.target.value)}
          autoComplete="off"
          autoFocus
          spellCheck={false}
          disabled={pending}
          className="min-h-11 rounded-card border border-border bg-surface px-3 text-text"
        />
      </label>
      {error ? (
        <p role="alert" className="text-sm text-danger">
          {error}
        </p>
      ) : null}
      <div className="flex flex-wrap gap-3">
        <Button type="submit" disabled={pending || phrase !== DELETE_PHRASE}>
          {pending ? "Deleting" : "Delete my account permanently"}
        </Button>
        <Button
          type="button"
          variant="secondary"
          disabled={pending}
          onClick={() => {
            setAsking(false);
            setPhrase("");
            setError(null);
          }}
        >
          Keep my account
        </Button>
      </div>
    </form>
  );
}
