"use client";

import { Button, Card, Heading, Input, Text } from "@untold/ui";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import type { ReconAction, ReconDecisionInput, ReconGroup } from "@/lib/api/types";
import { basisLabel, confidenceLabel, kindLabel } from "@/lib/extraction/format";
import type { IdentityActionResult } from "@/app/app/identity/actions";
import type { PromotionInput } from "@/lib/api/types";
import type { ReconActionResult } from "@/lib/extraction/types";
import { PromoteButton } from "@/components/identity/PromoteButton";

export interface GroupCardProps {
  group: ReconGroup;
  runId: string;
  /** provider id to display name */
  labels: Record<string, string>;
  decide: (groupId: string, body: ReconDecisionInput) => Promise<ReconActionResult>;
  /** Present only when promotion is available. A decision alone never changes the identity. */
  promote?: (body: PromotionInput) => Promise<IdentityActionResult>;
  /** Decision ids already in the identity. */
  promotedDecisionIds?: number[];
}

const badge = "rounded-pill border px-2.5 py-0.5 text-xs font-medium";

const kindText: Record<ReconGroup["kind"], string> = {
  contradiction: "Conflict",
  variation: "Described differently",
  agreement: "Agreement",
  unique: "One source",
};

const ambiguityText: Record<ReconGroup["ambiguity"][number], string> = {
  low_confidence: "Low confidence",
  inferred_only: "Only inferred",
  same_provider_only: "Same assistant twice",
  internal_difference: "One reply says two different things",
  incomplete_source: "From an incomplete reply",
};

function decisionText(group: ReconGroup, labels: Record<string, string>): string | null {
  const d = group.decision;
  if (!d) return null;
  const chosen = group.claims.filter((c) => d.chosen_discovery_ids.includes(c.discovery_id));
  const who = (c: (typeof chosen)[number]) => labels[c.provider] ?? c.provider;
  switch (d.action) {
    case "accept":
      return `You accepted ${chosen[0] ? `${who(chosen[0])}'s wording` : "a value"}. This is saved as your decision. It is not yet part of an identity card.`;
    case "keep_multiple":
      return `You chose to keep ${chosen.length} statements together. Saved as your decision.`;
    case "edit":
      return `You wrote your own version: “${d.label}: ${d.value}”. Saved as your decision.`;
    case "reject":
      return "You rejected this. It stays here with its sources, and you can decide again.";
    case "defer":
      return "You are deciding later. Nothing has been settled.";
  }
}

export function GroupCard({
  group: g,
  runId,
  labels,
  decide,
  promote,
  promotedDecisionIds = [],
}: GroupCardProps) {
  const router = useRouter();
  const [picked, setPicked] = useState<string[]>([]);
  const [editing, setEditing] = useState(false);
  const first = g.proposed ?? g.claims[0];
  const [label, setLabel] = useState(first?.label ?? "");
  const [value, setValue] = useState(first?.value ?? "");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const choosing = g.kind === "contradiction" || g.kind === "variation";
  const title = [...new Set(g.claims.map((c) => c.label))].join(" / ");
  const providerName = (p: string) => labels[p] ?? p;

  async function send(action: ReconAction, extra: Partial<ReconDecisionInput> = {}) {
    setPending(true);
    setError(null);
    try {
      const result = await decide(g.id, {
        run_id: runId,
        action,
        expected_decision_id: g.decision?.id ?? null,
        ...extra,
      });
      if (result.ok) {
        setPicked([]);
        setEditing(false);
        router.refresh();
        return;
      }
      if (result.code === "unauthenticated") {
        router.replace("/sign-in?next=/app/reconcile");
        return;
      }
      setError(result.message);
      if (result.code === "stale") router.refresh();
    } catch {
      setError("The mirror could not be reached. Nothing was saved.");
    } finally {
      setPending(false);
    }
  }

  function toggle(id: string) {
    setPicked((p) => (p.includes(id) ? p.filter((x) => x !== id) : [...p, id]));
  }

  function saveEdit(event: FormEvent) {
    event.preventDefault();
    if (!label.trim() || !value.trim()) {
      setError("Both the label and the description need some text.");
      return;
    }
    void send("edit", { label, value });
  }

  const note = decisionText(g, labels);
  const promotable =
    g.decision !== null &&
    ["accept", "edit", "keep_multiple"].includes(g.decision.action) &&
    !promotedDecisionIds.includes(g.decision.id);
  const promoted = g.decision !== null && promotedDecisionIds.includes(g.decision.id);
  return (
    <Card tone="raised" aria-label={`Comparison: ${title}`}>
      <div className="flex flex-wrap items-center gap-2">
        <span
          className={`${badge} ${g.kind === "contradiction" ? "border-danger text-danger" : "border-border-strong text-muted"}`}
        >
          {kindText[g.kind]}
        </span>
        <span
          className={`${badge} ${g.basis === "explicit" ? "border-accent text-accent-strong" : "border-accent-2 text-accent-2"}`}
        >
          {basisLabel[g.basis]}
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
        {g.ambiguity.map((a) => (
          <span key={a} className={`${badge} border-border-strong text-muted`}>
            {ambiguityText[a]}
          </span>
        ))}
        {g.decision ? (
          <span className={`${badge} border-accent bg-accent text-on-accent`}>
            {g.decision.action === "defer" ? "Deciding later" : "Decided by you"}
          </span>
        ) : null}
      </div>

      <Heading as="h3" size="subheading" className="mt-3">
        {title}
      </Heading>
      <Text size="small" tone="muted" className="mt-1">
        {g.reason}
      </Text>
      {g.kind === "agreement" || g.kind === "unique" ? (
        <Text size="small" tone="muted" className="mt-1">
          {g.confidence !== null ? `Combined confidence ${confidenceLabel(g.confidence)}. ` : ""}
          {g.kind === "agreement"
            ? `${g.independent_providers} ${g.independent_providers === 1 ? "assistant" : "assistants"} behind it.`
            : ""}
        </Text>
      ) : null}

      <ul className="mt-4 grid gap-3">
        {g.claims.map((c) => {
          const proposed = g.proposed?.discovery_id === c.discovery_id;
          const checkId = `pick-${g.id}-${c.discovery_id}`;
          return (
            <li key={c.discovery_id} className="rounded-card border border-border p-3">
              <div className="flex items-start gap-3">
                {choosing ? (
                  <input
                    id={checkId}
                    type="checkbox"
                    className="mt-1 size-5 accent-[var(--accent)]"
                    checked={picked.includes(c.discovery_id)}
                    onChange={() => toggle(c.discovery_id)}
                    disabled={pending}
                  />
                ) : null}
                <div className="min-w-0 flex-1">
                  <label htmlFor={choosing ? checkId : undefined} className="block">
                    <span className="text-xs font-semibold uppercase tracking-wide text-accent">
                      {providerName(c.provider)}
                      {proposed ? " · proposed wording" : ""}
                    </span>
                    <span className="mt-1 block text-text">
                      {c.label !== title ? <strong>{c.label}: </strong> : null}
                      {c.value}
                    </span>
                  </label>
                  <Text size="small" tone="muted" className="mt-1">
                    {basisLabel[c.basis]}, {confidenceLabel(c.confidence)} confidence
                    {c.discovery_status === "confirmed" || c.discovery_status === "edited"
                      ? ", already reviewed by you"
                      : ""}
                    .
                  </Text>
                  <details className="mt-1 text-sm">
                    <summary className="min-h-11 cursor-pointer py-2 text-accent underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent">
                      Evidence from {providerName(c.provider)}
                    </summary>
                    <ul className="mt-2 grid gap-2">
                      {c.evidence.map((e, i) => (
                        <li key={i} className="rounded-card border border-border p-2">
                          <span className="text-xs font-semibold uppercase tracking-wide text-accent">
                            {kindLabel[e.kind]}
                          </span>
                          <p className="mt-1 text-text">{e.text}</p>
                        </li>
                      ))}
                    </ul>
                  </details>
                </div>
              </div>
            </li>
          );
        })}
      </ul>

      {g.not_mentioned_by.length > 0 ? (
        <Text size="small" tone="muted" className="mt-3">
          Not mentioned by {g.not_mentioned_by.map((n) => providerName(n.provider)).join(", ")}.
          Silence is not disagreement.
        </Text>
      ) : null}

      {note ? (
        <p role="status" className="mt-3 rounded-card border border-accent/60 p-3 text-sm">
          {note}
        </p>
      ) : null}
      {promoted ? (
        <p role="status" className="mt-3 rounded-card border border-accent/60 p-3 text-sm">
          This is in your identity.{" "}
          <Link href="/app/identity" className="text-accent underline underline-offset-4">
            See your identity
          </Link>
        </p>
      ) : null}
      {promotable && promote && g.decision ? (
        <PromoteButton
          groupId={g.id}
          runId={runId}
          decisionId={g.decision.id}
          title={title}
          promote={promote}
        />
      ) : null}
      {g.previous_decision_outdated && !g.decision ? (
        <p role="status" className="mt-3 rounded-card border border-accent-2/60 p-3 text-sm">
          You decided on an earlier version of this group. What it contains has changed, so that
          decision no longer applies.
        </p>
      ) : null}
      {error ? (
        <p
          role="alert"
          className="mt-3 rounded-card border border-danger/60 p-2 text-sm text-danger"
        >
          {error}
        </p>
      ) : null}

      {editing ? (
        <form onSubmit={saveEdit} noValidate className="mt-4 grid gap-4">
          <Input
            label="Your label"
            value={label}
            onChange={(e) => setLabel(e.target.value)}
            hint="Up to 80 characters."
          />
          <Input
            label="Your description"
            value={value}
            onChange={(e) => setValue(e.target.value)}
            hint="Up to 400 characters, one line."
          />
          <div className="flex flex-wrap gap-3">
            <Button type="submit" disabled={pending}>
              Save my version
            </Button>
            <Button
              variant="secondary"
              disabled={pending}
              onClick={() => {
                setEditing(false);
                setError(null);
              }}
            >
              Cancel
            </Button>
          </div>
        </form>
      ) : (
        <div className="mt-4 grid gap-2">
          {choosing ? (
            <Text size="small" tone="muted" id={`hint-${g.id}`}>
              Tick one statement to accept it, or two or more to keep them together.
            </Text>
          ) : null}
          <div className="flex flex-wrap gap-3">
            {choosing ? (
              <>
                <Button
                  onClick={() => send("accept", { chosen_discovery_ids: picked })}
                  disabled={pending || picked.length !== 1}
                  aria-describedby={`hint-${g.id}`}
                >
                  Accept selected
                </Button>
                <Button
                  variant="secondary"
                  onClick={() => send("keep_multiple", { chosen_discovery_ids: picked })}
                  disabled={pending || picked.length < 2}
                  aria-describedby={`hint-${g.id}`}
                >
                  Keep selected together
                </Button>
              </>
            ) : (
              <Button onClick={() => send("accept")} disabled={pending}>
                Accept this
              </Button>
            )}
            <Button variant="secondary" onClick={() => setEditing(true)} disabled={pending}>
              Write my own
            </Button>
            <Button variant="secondary" onClick={() => send("reject")} disabled={pending}>
              Reject
            </Button>
            <Button variant="secondary" onClick={() => send("defer")} disabled={pending}>
              Decide later
            </Button>
          </div>
        </div>
      )}
    </Card>
  );
}
