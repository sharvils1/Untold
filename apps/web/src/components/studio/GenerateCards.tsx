"use client";

import { Button, Text } from "@untold/ui";
import { useRouter } from "next/navigation";
import { useState } from "react";
import type { StudioActionResult } from "@/app/app/studio/actions";
import { studioCopy } from "@/copy/haunted";

export interface GenerateCardsProps {
  identityRevision: number;
  label: string;
  generate: (expectedIdentityRevision: number) => Promise<StudioActionResult>;
}

export function GenerateCards({ identityRevision, label, generate }: GenerateCardsProps) {
  const router = useRouter();
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState<{ tone: "ok" | "error"; text: string } | null>(null);

  async function go() {
    setPending(true);
    setMessage(null);
    try {
      const result = await generate(identityRevision);
      if (result.ok) {
        setMessage({
          tone: "ok",
          text: result.count ? studioCopy.made(result.count) : studioCopy.nothingNew,
        });
        router.refresh();
      } else if (result.code === "unauthenticated") {
        router.replace("/sign-in?next=/app/studio");
      } else {
        setMessage({ tone: "error", text: result.message });
        if (result.code === "stale") router.refresh();
      }
    } catch {
      setMessage({ tone: "error", text: "The mirror could not be reached. Nothing was made." });
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="grid gap-3">
      <div>
        <Button onClick={go} disabled={pending}>
          {pending ? "Conjuring…" : label}
        </Button>
      </div>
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
