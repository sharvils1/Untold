"use client";

import { Button } from "@untold/ui";
import { useRouter } from "next/navigation";
import { useState, useTransition } from "react";

type Result =
  { ok: true; state?: string; id?: string } | { ok: false; code: string; message: string };

/**
 * One action, one button. Destructive actions ask first, in place, with the consequence in words.
 * A failure is shown next to the button and nothing is hidden; success refreshes the page data so
 * the screen always shows the server's state, never a guess.
 */
export function ActionButton({
  label,
  action,
  variant = "secondary",
  confirm,
  confirmLabel,
  onDone,
  describedBy,
  className,
}: {
  label: string;
  action: () => Promise<Result>;
  variant?: "primary" | "secondary";
  /** If set, the first click asks this question and shows a confirm and a cancel button. */
  confirm?: string;
  confirmLabel?: string;
  onDone?: (result: Extract<Result, { ok: true }>) => void;
  describedBy?: string;
  className?: string;
}) {
  const router = useRouter();
  const [pending, start] = useTransition();
  const [asking, setAsking] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function go() {
    setAsking(false);
    setError(null);
    start(async () => {
      const result = await action();
      if (!result.ok) {
        setError(result.message);
        if (result.code === "unauthenticated") router.push("/sign-in");
        return;
      }
      onDone?.(result);
      router.refresh();
    });
  }

  return (
    <span className={`inline-flex flex-col gap-1 ${className ?? ""}`}>
      {asking && confirm ? (
        <span role="group" aria-label={confirm} className="flex flex-wrap items-center gap-2">
          <span className="text-sm text-text">{confirm}</span>
          <Button variant="primary" onClick={go} disabled={pending}>
            {confirmLabel ?? "Yes"}
          </Button>
          <Button variant="secondary" onClick={() => setAsking(false)}>
            Cancel
          </Button>
        </span>
      ) : (
        <Button
          variant={variant}
          disabled={pending}
          aria-describedby={describedBy}
          onClick={() => (confirm ? setAsking(true) : go())}
        >
          {label}
        </Button>
      )}
      {error ? (
        <span role="alert" className="text-sm text-danger">
          {error}
        </span>
      ) : null}
    </span>
  );
}
