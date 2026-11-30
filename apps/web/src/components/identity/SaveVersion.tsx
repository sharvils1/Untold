"use client";

import { Button, Text } from "@untold/ui";
import { useRouter } from "next/navigation";
import { useState } from "react";
import type { IdentityActionResult } from "@/app/app/identity/actions";

export interface SaveVersionProps {
  revision: number;
  save: (expectedRevision: number) => Promise<IdentityActionResult>;
}

export function SaveVersion({ revision, save }: SaveVersionProps) {
  const router = useRouter();
  const [pending, setPending] = useState(false);
  const [message, setMessage] = useState<{ tone: "ok" | "error"; text: string } | null>(null);

  async function go() {
    setPending(true);
    setMessage(null);
    try {
      const result = await save(revision);
      if (result.ok) {
        setMessage({
          tone: "ok",
          text:
            result.status === "unchanged"
              ? "Nothing has changed since your last saved version."
              : "Version saved.",
        });
        router.refresh();
      } else if (result.code === "unauthenticated") {
        router.replace("/sign-in?next=/app/identity/versions");
      } else {
        setMessage({ tone: "error", text: result.message });
        if (result.code === "stale") router.refresh();
      }
    } catch {
      setMessage({ tone: "error", text: "The mirror could not be reached. Nothing was saved." });
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="grid gap-3">
      <div>
        <Button onClick={go} disabled={pending}>
          Save this version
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
