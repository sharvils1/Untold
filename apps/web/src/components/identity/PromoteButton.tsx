"use client";

import { Button, Text } from "@untold/ui";
import { useRouter } from "next/navigation";
import { useState } from "react";
import type { IdentityActionResult } from "@/app/app/identity/actions";
import type { PromotionInput } from "@/lib/api/types";

export interface PromoteButtonProps {
  groupId: string;
  runId: string;
  decisionId: number;
  title: string;
  promote: (body: PromotionInput) => Promise<IdentityActionResult>;
}

/** An explicit second step: a decision alone never changes the identity. */
export function PromoteButton({ groupId, runId, decisionId, title, promote }: PromoteButtonProps) {
  const router = useRouter();
  const [asking, setAsking] = useState(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function go() {
    setPending(true);
    setError(null);
    try {
      const result = await promote({
        group_id: groupId,
        run_id: runId,
        decision_id: decisionId,
        confirm: true,
      });
      if (result.ok) {
        router.refresh();
      } else if (result.code === "unauthenticated") {
        router.replace("/sign-in?next=/app/reconcile");
      } else {
        setError(result.message);
        if (result.code === "stale") router.refresh();
      }
    } catch {
      setError("The mirror could not be reached. Nothing was added.");
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="mt-3 grid gap-2">
      {asking ? (
        <div
          role="group"
          aria-label={`Confirm adding ${title} to your identity`}
          className="rounded-card border border-accent/60 p-3"
        >
          <Text size="small">
            Add <strong>{title}</strong> to your identity? It starts private and you can change or
            remove it at any time.
          </Text>
          <div className="mt-3 flex flex-wrap gap-3">
            <Button onClick={go} disabled={pending}>
              Yes, add it
            </Button>
            <Button variant="secondary" onClick={() => setAsking(false)} disabled={pending}>
              Not now
            </Button>
          </div>
        </div>
      ) : (
        <div>
          <Button onClick={() => setAsking(true)}>Add to my identity…</Button>
        </div>
      )}
      {error ? (
        <p role="alert" className="rounded-card border border-danger/60 p-2 text-sm text-danger">
          {error}
        </p>
      ) : null}
    </div>
  );
}
