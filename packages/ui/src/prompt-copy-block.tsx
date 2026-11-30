"use client";

import { useRef, useState } from "react";
import { Button } from "./button";
import { cn } from "./cn";

export interface PromptCopyBlockProps {
  /** Accessible name of the text region, for example "Extraction prompt for Claude". */
  label: string;
  text: string;
  className?: string;
}

type CopyState = "idle" | "copied" | "failed";

/**
 * Read-only text with a copy action. The result is announced politely. If the clipboard API is
 * unavailable or denied, the text is selected and the message says to copy it manually, so the
 * control never claims success it did not achieve.
 */
export function PromptCopyBlock({ label, text, className }: PromptCopyBlockProps) {
  const [state, setState] = useState<CopyState>("idle");
  const areaRef = useRef<HTMLTextAreaElement>(null);

  async function copy() {
    try {
      if (!navigator.clipboard?.writeText) throw new Error("clipboard unavailable");
      await navigator.clipboard.writeText(text);
      setState("copied");
    } catch {
      areaRef.current?.focus();
      areaRef.current?.select();
      setState("failed");
    }
  }

  return (
    <div className={cn("flex flex-col gap-3", className)}>
      <label htmlFor="prompt-text" className="sr-only">
        {label}
      </label>
      <textarea
        id="prompt-text"
        ref={areaRef}
        readOnly
        value={text}
        rows={14}
        className="min-h-64 w-full resize-y rounded-card border border-border-strong bg-bg-deep p-4 font-mono text-sm leading-relaxed text-text focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
      />
      <div className="flex flex-wrap items-center gap-3">
        <Button onClick={copy} onBlur={() => setState("idle")}>
          {state === "copied" ? "Copied" : "Copy prompt"}
        </Button>
        <p role="status" aria-live="polite" className="text-sm text-muted">
          {state === "copied" ? "The prompt is on your clipboard." : null}
          {state === "failed"
            ? "Your browser blocked copying. The text is selected: press Ctrl+C (or Cmd+C)."
            : null}
        </p>
      </div>
    </div>
  );
}
