"use client";

import { Button, Text } from "@untold/ui";
import { useRouter } from "next/navigation";
import { useState } from "react";
import type { ReconActionResult } from "@/lib/extraction/types";

export function ReconcileButton({
  reconcile,
  label,
}: {
  reconcile: () => Promise<ReconActionResult>;
  label: string;
}) {
  const router = useRouter();
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState<string | null>(null);

  async function go() {
    setPending(true);
    setMessage(null);
    try {
      const result = await reconcile();
      if (result.ok) {
        if (result.status === "unchanged") setMessage("Nothing has changed since the last time.");
        router.refresh();
      } else if (result.code === "unauthenticated") {
        router.replace("/sign-in?next=/app/reconcile");
      } else {
        setMessage(result.message);
      }
    } catch {
      setMessage("The mirror could not be reached. Nothing was changed.");
    } finally {
      setPending(false);
    }
  }

  return (
    <div>
      <Button onClick={go} disabled={pending}>
        {pending ? "Comparing…" : label}
      </Button>
      {message ? (
        <Text size="small" tone="muted" className="mt-2" role="status">
          {message}
        </Text>
      ) : null}
    </div>
  );
}
