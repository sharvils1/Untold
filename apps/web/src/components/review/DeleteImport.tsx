"use client";

import { Button, Text } from "@untold/ui";
import { useRouter } from "next/navigation";
import { useRef, useState } from "react";
import type { DeleteActionResult } from "@/lib/extraction/types";

export interface DeleteImportProps {
  extractionId: string;
  providerLabel: string;
  remove: (extractionId: string) => Promise<DeleteActionResult>;
  /** Where to go after deleting. Omit to stay on the current page and refresh it. */
  afterDeleteHref?: string;
}

/** Two-step, keyboard-operable permanent deletion of one import. */
export function DeleteImport({
  extractionId,
  providerLabel,
  remove,
  afterDeleteHref,
}: DeleteImportProps) {
  const router = useRouter();
  const [asking, setAsking] = useState(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const opener = useRef<HTMLDivElement>(null);

  async function confirm() {
    setPending(true);
    setError(null);
    try {
      const result = await remove(extractionId);
      if (result.ok || result.code === "not_found") {
        if (afterDeleteHref) router.replace(afterDeleteHref);
        else router.refresh();
        return;
      }
      if (result.code === "unauthenticated") {
        router.replace("/sign-in?next=/app/review");
        return;
      }
      setError(result.message);
    } catch {
      setError("The mirror could not be reached. Nothing was deleted.");
    } finally {
      setPending(false);
    }
  }

  function cancel() {
    setAsking(false);
    setError(null);
    requestAnimationFrame(() => opener.current?.querySelector("button")?.focus());
  }

  if (!asking) {
    return (
      <div ref={opener}>
        <Button variant="secondary" onClick={() => setAsking(true)}>
          Delete this import
        </Button>
      </div>
    );
  }
  return (
    <div
      ref={opener}
      role="group"
      aria-label={`Delete the ${providerLabel} import`}
      className="rounded-card border border-danger/60 p-4"
      onKeyDown={(e) => {
        if (e.key === "Escape" && !pending) cancel();
      }}
    >
      <Text size="small">
        This permanently deletes this {providerLabel} import and every discovery from it, including
        your confirmations, edits and rejections. It cannot be undone. To bring it back you would
        copy a new prompt and paste a new reply. Statements you already added to your identity stay
        there, marked as having lost their source, until you remove them.
      </Text>
      {error ? (
        <p role="alert" className="mt-3 text-sm text-danger">
          {error}
        </p>
      ) : null}
      <div className="mt-3 flex flex-wrap gap-3">
        <Button onClick={confirm} disabled={pending} autoFocus>
          {pending ? "Deleting�" : "Delete permanently"}
        </Button>
        <Button variant="secondary" onClick={cancel} disabled={pending}>
          Keep it
        </Button>
      </div>
    </div>
  );
}
