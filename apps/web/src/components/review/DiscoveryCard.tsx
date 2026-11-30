"use client";

import { Button, Card, Heading, Input, Text } from "@untold/ui";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import type { Decision, Discovery } from "@/lib/api/types";
import {
  basisLabel,
  confidenceLabel,
  kindLabel,
  shortId,
  statusLabel,
} from "@/lib/extraction/format";
import type { DecisionActionResult } from "@/lib/extraction/types";

export interface DiscoveryCardProps {
  discovery: Discovery;
  providerLabel: string;
  decide: (id: string, decision: Decision) => Promise<DecisionActionResult>;
}

const badge = "rounded-pill border px-2.5 py-0.5 text-xs font-medium";

export function DiscoveryCard({ discovery: d, providerLabel, decide }: DiscoveryCardProps) {
  const router = useRouter();
  const [editing, setEditing] = useState(false);
  const [label, setLabel] = useState(d.label);
  const [value, setValue] = useState(d.value);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function send(decision: Decision): Promise<boolean> {
    setPending(true);
    setError(null);
    try {
      const result = await decide(d.id, decision);
      if (result.ok) {
        router.refresh();
        return true;
      }
      if (result.code === "unauthenticated") {
        router.replace(`/sign-in?next=/app/review/${d.source.extraction_id}`);
        return false;
      }
      setError(result.message);
    } catch {
      setError("The mirror could not be reached. Nothing was changed.");
    } finally {
      setPending(false);
    }
    return false;
  }

  async function saveEdit(event: FormEvent) {
    event.preventDefault();
    if (!label.trim() || !value.trim()) {
      setError("Both the label and the description need some text.");
      return;
    }
    if (await send({ action: "edit", label, value })) setEditing(false);
  }

  const rejected = d.status === "rejected";
  const inferredLike = d.basis !== "explicit";
  const edited = d.original_label !== d.label || d.original_value !== d.value;

  return (
    <Card
      tone={rejected ? "surface" : "raised"}
      className={rejected ? "opacity-80" : undefined}
      aria-label={`Discovery: ${d.label}`}
    >
      <div className="flex flex-wrap items-center gap-2">
        <span
          className={`${badge} ${inferredLike ? "border-accent-2 text-accent-2" : "border-accent text-accent-strong"}`}
        >
          {basisLabel[d.basis]}
        </span>
        <span
          className={`${badge} ${d.status === "confirmed" || d.status === "edited" ? "border-accent bg-accent text-on-accent" : "border-border-strong text-muted"}`}
        >
          {statusLabel(d.status, providerLabel)}
        </span>
        <span className={`${badge} inline-flex items-center gap-1 border-border-strong text-muted`}>
          <svg
            aria-hidden="true"
            viewBox="0 0 24 24"
            className="size-3.5"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
          >
            <rect x="5" y="11" width="14" height="9" rx="2" />
            <path d="M8 11V8a4 4 0 0 1 8 0v3" />
          </svg>
          Private
        </span>
        {d.conflict ? (
          <span className={`${badge} border-danger text-danger`}>
            Conflicts with another statement
          </span>
        ) : null}
      </div>

      {editing ? (
        <form onSubmit={saveEdit} noValidate className="mt-4 grid gap-4">
          <Input
            label="Label"
            value={label}
            onChange={(e) => setLabel(e.target.value)}
            hint="Up to 80 characters."
          />
          <Input
            label="Description"
            value={value}
            onChange={(e) => setValue(e.target.value)}
            hint="Up to 400 characters, one line."
          />
          <div className="flex flex-wrap gap-3">
            <Button type="submit" disabled={pending}>
              Save edit
            </Button>
            <Button
              variant="secondary"
              disabled={pending}
              onClick={() => {
                setEditing(false);
                setLabel(d.label);
                setValue(d.value);
                setError(null);
              }}
            >
              Cancel
            </Button>
          </div>
        </form>
      ) : (
        <>
          <Heading as="h3" size="subheading" className="mt-3">
            {d.label}
          </Heading>
          <Text className="mt-1">{d.value}</Text>
          <Text size="small" tone="muted" className="mt-2">
            {d.basis === "explicit" ? "Confidence" : "The assistant's confidence"}{" "}
            {confidenceLabel(d.confidence)}
            {inferredLike && d.status === "proposed" ? ". Not a confirmed fact." : ""}
          </Text>
        </>
      )}

      {error ? (
        <p
          role="alert"
          className="mt-3 rounded-card border border-danger/60 p-2 text-sm text-danger"
        >
          {error}
        </p>
      ) : null}

      {!editing ? (
        <div className="mt-4 flex flex-wrap gap-3">
          {rejected ? (
            <Button
              variant="secondary"
              onClick={() => send({ action: "confirm" })}
              disabled={pending}
            >
              Restore and confirm
            </Button>
          ) : (
            <>
              {d.status === "proposed" ? (
                <Button onClick={() => send({ action: "confirm" })} disabled={pending}>
                  Confirm
                </Button>
              ) : null}
              <Button variant="secondary" onClick={() => setEditing(true)} disabled={pending}>
                Edit
              </Button>
              <Button
                variant="secondary"
                onClick={() => send({ action: "reject" })}
                disabled={pending}
              >
                Reject
              </Button>
            </>
          )}
        </div>
      ) : null}

      <details className="mt-4 text-sm">
        <summary className="min-h-11 cursor-pointer py-2 text-accent underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent">
          Where this came from
        </summary>
        <div className="mt-2 grid gap-3">
          <p className="text-muted">
            Proposed by {providerLabel}, part {d.source.chunk_index} of {d.source.chunk_total},
            imported{" "}
            {new Date(d.source.imported_at).toLocaleString("en-GB", {
              dateStyle: "medium",
              timeStyle: "short",
              timeZone: "UTC",
            })}{" "}
            UTC. Extraction {shortId(d.source.extraction_id)}.
          </p>
          <ul className="grid gap-2">
            {d.evidence.map((e, i) => (
              <li key={i} className="rounded-card border border-border p-3">
                <span className="text-xs font-semibold uppercase tracking-wide text-accent">
                  {kindLabel[e.kind]}
                </span>
                <p className="mt-1 text-text">{e.text}</p>
              </li>
            ))}
          </ul>
          {edited ? (
            <p className="text-muted">
              Originally proposed as <span className="text-text">{d.original_label}</span>:{" "}
              {d.original_value}
            </p>
          ) : null}
        </div>
      </details>
    </Card>
  );
}
