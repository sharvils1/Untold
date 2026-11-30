"use client";

import { Button, ButtonLink, Card, Heading, Stack, Text } from "@untold/ui";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { importCopy } from "@/copy/haunted";
import type { ExtractionStatus, ImportWarning } from "@/lib/api/types";
import { describePath } from "@/lib/extraction/format";
import type { ImportActionResult } from "@/lib/extraction/types";
import { ChunkProgress } from "./ChunkProgress";

const MAX_CHARS = 100_000;

export interface ImportPanelProps {
  provider: string;
  providerLabel: string;
  importResponse: (provider: string, text: string) => Promise<ImportActionResult>;
}

type Outcome =
  | {
      kind: "partial";
      alreadyImported: boolean;
      extraction: ExtractionStatus;
      warnings: ImportWarning[];
      added: number;
    }
  | { kind: "done"; extraction: ExtractionStatus; warnings: ImportWarning[]; added: number }
  | { kind: "error"; code: string; message: string; details?: { path: string; message: string }[] };

export function ImportPanel({ provider, providerLabel, importResponse }: ImportPanelProps) {
  const router = useRouter();
  const [text, setText] = useState("");
  const [pending, setPending] = useState(false);
  const [outcome, setOutcome] = useState<Outcome | null>(null);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (!text.trim()) {
      setOutcome({
        kind: "error",
        code: "empty_input",
        message: "Paste the assistant's reply first.",
      });
      return;
    }
    setPending(true);
    setOutcome(null);
    try {
      const result = await importResponse(provider, text);
      if (!result.ok) {
        if (result.code === "unauthenticated") {
          router.replace(`/sign-in?next=/app/summon/${provider}/import`);
          return;
        }
        setOutcome({ kind: "error", ...result });
        return;
      }
      if (result.extraction.complete && result.status === "imported") {
        if (result.warnings.length === 0) {
          router.push(`/app/review/${result.extraction.extraction_id}`);
          return;
        }
        setText("");
        setOutcome({
          kind: "done",
          extraction: result.extraction,
          warnings: result.warnings,
          added: result.discoveriesAdded,
        });
        return;
      }
      setText("");
      setOutcome({
        kind: "partial",
        alreadyImported: result.status === "already_imported",
        extraction: result.extraction,
        warnings: result.warnings,
        added: result.discoveriesAdded,
      });
    } catch {
      setOutcome({
        kind: "error",
        code: "error",
        message: "The mirror could not be reached. What you pasted is still here. Try again.",
      });
    } finally {
      setPending(false);
    }
  }

  return (
    <Stack gap="lg">
      <ol className="grid gap-3 sm:grid-cols-3">
        {importCopy.steps.map((step, i) => (
          <li key={step}>
            <Card className="h-full">
              <p className="font-display text-sm text-accent-2">
                <span className="sr-only">Step </span>
                {String(i + 1).padStart(2, "0")}
              </p>
              <Text size="small" className="mt-2">
                {step}
              </Text>
            </Card>
          </li>
        ))}
      </ol>

      <form onSubmit={onSubmit} noValidate>
        <Stack gap="md">
          <label htmlFor="reply" className="text-sm font-medium text-text">
            {importCopy.pasteLabel} ({providerLabel})
          </label>
          <textarea
            id="reply"
            name="reply"
            value={text}
            onChange={(e) => setText(e.target.value)}
            rows={14}
            spellCheck={false}
            aria-describedby="reply-hint"
            aria-invalid={outcome?.kind === "error" ? true : undefined}
            className="min-h-64 w-full resize-y rounded-card border border-border-strong bg-bg-deep p-4 font-mono text-sm leading-relaxed text-text placeholder:text-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
          />
          <p id="reply-hint" className="text-sm text-muted">
            {importCopy.pasteHint} {text.length.toLocaleString("en-US")} of{" "}
            {MAX_CHARS.toLocaleString("en-US")} characters.
          </p>
          <div>
            <Button
              type="submit"
              size="lg"
              disabled={pending || text.length > MAX_CHARS}
              aria-busy={pending}
            >
              {pending ? importCopy.pending : importCopy.submit}
            </Button>
          </div>
        </Stack>
      </form>

      <div aria-live="polite">
        {outcome?.kind === "error" ? (
          <div role="alert" className="rounded-card border border-danger/60 p-4">
            <Heading as="h2" size="subheading">
              The mirror could not use that reply
            </Heading>
            <Text size="small" className="mt-2">
              {outcome.message}
            </Text>
            {outcome.details?.length ? (
              <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-muted">
                {outcome.details.map((d, i) => (
                  <li key={`${d.path}-${i}`}>
                    <span className="text-text">{describePath(d.path)}</span> {d.message}
                  </li>
                ))}
              </ul>
            ) : null}
          </div>
        ) : null}

        {outcome?.kind === "done" ? (
          <Card tone="raised" className="untold-rise">
            <Stack gap="md">
              <Heading as="h2" size="subheading">
                The reply is complete
              </Heading>
              <Text size="small" tone="muted">
                {outcome.added} discover{outcome.added === 1 ? "y" : "ies"} added. A few things were
                changed on the way in:
              </Text>
              <WarningList warnings={outcome.warnings} />
              <div>
                <ButtonLink
                  href={`/app/review/${outcome.extraction.extraction_id}`}
                  linkComponent={Link}
                >
                  Open your reflection
                </ButtonLink>
              </div>
            </Stack>
          </Card>
        ) : null}

        {outcome?.kind === "partial" ? (
          <Card tone="raised" className="untold-rise">
            <Stack gap="md">
              <Heading as="h2" size="subheading">
                {outcome.alreadyImported ? importCopy.alreadyTitle : importCopy.incompleteTitle}
              </Heading>
              {outcome.alreadyImported ? (
                <Text size="small" tone="muted">
                  {importCopy.alreadyText}
                </Text>
              ) : (
                <Text size="small" tone="muted">
                  {outcome.added} discover{outcome.added === 1 ? "y" : "ies"} added.
                </Text>
              )}
              <ChunkProgress status={outcome.extraction} />
              <Text size="small">
                {outcome.extraction.complete
                  ? "The reply is complete."
                  : `The reply is not complete. Paste part ${outcome.extraction.missing.join(", ")} to finish. Until then you can review what has arrived.`}
              </Text>
              {outcome.warnings.length ? <WarningList warnings={outcome.warnings} /> : null}
              <div>
                <ButtonLink
                  href={`/app/review/${outcome.extraction.extraction_id}`}
                  linkComponent={Link}
                  variant="secondary"
                >
                  {outcome.extraction.complete ? "Open your reflection" : "Review what has arrived"}
                </ButtonLink>
              </div>
            </Stack>
          </Card>
        ) : null}
      </div>
    </Stack>
  );
}

function WarningList({ warnings }: { warnings: ImportWarning[] }) {
  return (
    <ul className="list-disc space-y-1 pl-5 text-sm text-muted">
      {warnings.map((w, i) => (
        <li key={`${w.code}-${i}`}>
          {w.attribute_id ? `${w.attribute_id}: ` : ""}
          {w.message}
        </li>
      ))}
    </ul>
  );
}
