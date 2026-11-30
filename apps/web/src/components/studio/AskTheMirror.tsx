"use client";

import { Button, Heading, Input, Text } from "@untold/ui";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import type { AiResult } from "@/app/app/studio/ai-actions";
import { aiCopy } from "@/copy/ai";
import type { AiCreateResult, AiPreview, AiProposal, CardRecord } from "@/lib/api/types";
import { CardView } from "./CardView";

export interface AskTheMirrorActions {
  preview: (ids: string[]) => Promise<AiResult<AiPreview>>;
  create: (
    ids: string[],
    expectedIdentityRevision: number,
    payloadHash: string,
  ) => Promise<AiResult<AiCreateResult>>;
  accept: (
    id: string,
    body: { title?: string; description?: string; expected_version?: number },
  ) => Promise<AiResult<{ card: CardRecord; created: boolean }>>;
  reject: (id: string) => Promise<AiResult<{ status: "rejected" }>>;
}

export interface AskTheMirrorProps {
  card: CardRecord;
  /** null when the server has AI wording switched off or its status could not be read. */
  available: boolean;
  actions: AskTheMirrorActions;
}

type Step = "choose" | "preview" | "sending" | "results";
type Notice = { tone: "ok" | "error"; text: string; href?: string };

function errorText(code: string, message: string): string {
  const known = aiCopy.ask.errors as Record<string, string>;
  if (code === "stale_identity") return known.stale ?? message;
  return known[code] ?? message ?? known.generic ?? "";
}

export function AskTheMirror({ card, available, actions }: AskTheMirrorProps) {
  const router = useRouter();
  const claims = card.content.claims;
  const [step, setStep] = useState<Step>("choose");
  const [chosen, setChosen] = useState<string[]>(claims.map((c) => c.attribute_id));
  const [preview, setPreview] = useState<AiPreview | null>(null);
  const [result, setResult] = useState<AiCreateResult | null>(null);
  const [decided, setDecided] = useState<Record<string, "accepted" | "rejected">>({});
  const [notice, setNotice] = useState<Notice | null>(null);
  const [busy, setBusy] = useState(false);

  if (!available) {
    return (
      <section aria-labelledby="ask-title" className="grid max-w-xl gap-2">
        <Heading as="h2" size="heading" id="ask-title">
          {aiCopy.ask.title}
        </Heading>
        <Text tone="muted" size="small">
          {aiCopy.ask.unavailable}
        </Text>
      </section>
    );
  }

  function fail(code: string, message: string, unauthenticated?: boolean) {
    if (unauthenticated) {
      router.replace(`/sign-in?next=/app/studio/${card.id}`);
      return;
    }
    setNotice({ tone: "error", text: errorText(code, message) });
    if (code === "stale_identity" || code === "stale_proposal") router.refresh();
  }

  async function show() {
    if (chosen.length === 0) {
      setNotice({ tone: "error", text: "Tick at least one statement." });
      return;
    }
    setBusy(true);
    setNotice(null);
    try {
      const r = await actions.preview(chosen);
      if (r.ok) {
        setPreview(r.data);
        setStep("preview");
      } else fail(r.code, r.message, r.unauthenticated);
    } catch {
      setNotice({ tone: "error", text: aiCopy.ask.errors.generic });
    } finally {
      setBusy(false);
    }
  }

  async function send() {
    if (!preview) return;
    setStep("sending");
    setNotice(null);
    try {
      const r = await actions.create(chosen, preview.identity_revision, preview.payload_hash);
      if (r.ok) {
        setResult(r.data);
        setDecided({});
        setStep("results");
      } else {
        fail(r.code, r.message, r.unauthenticated);
        setStep("preview");
      }
    } catch {
      setNotice({ tone: "error", text: aiCopy.ask.errors.generic });
      setStep("preview");
    }
  }

  function reset() {
    setStep("choose");
    setPreview(null);
    setResult(null);
    setNotice(null);
  }

  return (
    <section aria-labelledby="ask-title" className="grid max-w-2xl gap-4">
      <Heading as="h2" size="heading" id="ask-title">
        {aiCopy.ask.title}
      </Heading>
      <Text tone="muted" size="small">
        {aiCopy.ask.lead}
      </Text>

      {step === "choose" ? (
        <fieldset className="grid gap-2">
          <legend className="mb-1 text-sm font-medium text-text">{aiCopy.ask.choose}</legend>
          <Text tone="muted" size="small">
            {aiCopy.ask.chooseHelp}
          </Text>
          {claims.map((c) => (
            <label key={c.attribute_id} className="flex min-h-11 items-center gap-3 text-text">
              <input
                type="checkbox"
                checked={chosen.includes(c.attribute_id)}
                onChange={() =>
                  setChosen((k) =>
                    k.includes(c.attribute_id)
                      ? k.filter((x) => x !== c.attribute_id)
                      : [...k, c.attribute_id],
                  )
                }
                className="size-5 accent-[var(--accent)] focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
              />
              {c.label}
            </label>
          ))}
          <div>
            <Button onClick={() => void show()} disabled={busy}>
              {aiCopy.ask.show}
            </Button>
          </div>
        </fieldset>
      ) : null}

      {step === "preview" && preview ? (
        <div className="grid gap-4" role="group" aria-labelledby="send-title">
          <Heading as="h3" size="subheading" id="send-title">
            {aiCopy.ask.sendTitle}
          </Heading>
          <Text tone="muted" size="small">
            {aiCopy.ask.sendHelp}
          </Text>
          <ul className="grid gap-2">
            {preview.payload.claims.map((c) => (
              <li key={c.alias} className="rounded-card border border-border bg-surface p-3">
                <Text size="small" tone="muted">
                  {c.kind}
                  {c.confidence ? `, confidence ${c.confidence}` : ""}
                </Text>
                <Text className="font-medium">{c.label}</Text>
                <Text size="small">{c.value}</Text>
              </li>
            ))}
          </ul>
          <details>
            <summary className="inline-flex min-h-11 cursor-pointer items-center text-accent underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent">
              {aiCopy.ask.instructions}
            </summary>
            <Text size="small" className="mt-2">
              {preview.instructions}
            </Text>
          </details>
          <Text size="small" tone="muted">
            {preview.provider}, {preview.model}.{" "}
            {aiCopy.ask.quota(preview.quota.hour?.left ?? null)}
          </Text>
          <div className="flex flex-wrap gap-3">
            <Button onClick={() => void send()}>{aiCopy.ask.send(preview.provider)}</Button>
            <Button variant="ghost" onClick={reset}>
              {aiCopy.ask.cancel}
            </Button>
          </div>
        </div>
      ) : null}

      {step === "sending" ? (
        <div role="status" className="rounded-card border border-border-strong bg-surface p-4">
          <Text className="font-medium">{aiCopy.ask.working}</Text>
          <Text size="small" tone="muted">
            {aiCopy.ask.workingHelp}
          </Text>
        </div>
      ) : null}

      {step === "results" && result ? (
        <div className="grid gap-6">
          {result.proposals.length === 0 ? (
            <Text role="status">{aiCopy.ask.none}</Text>
          ) : (
            <ul className="grid gap-8">
              {result.proposals.map((p) => (
                <li key={p.id}>
                  <ProposalCard
                    proposal={p}
                    state={decided[p.id]}
                    actions={actions}
                    onDone={(outcome, n) => {
                      setDecided((d) => ({ ...d, [p.id]: outcome }));
                      setNotice(n);
                      if (outcome === "accepted") router.refresh();
                    }}
                    onFail={fail}
                  />
                </li>
              ))}
            </ul>
          )}
          {result.rejected.length > 0 ? (
            <Text size="small" tone="muted" role="status">
              {aiCopy.ask.rejected(result.rejected.length)}
            </Text>
          ) : null}
          <div>
            <Button variant="secondary" onClick={reset}>
              {aiCopy.ask.retry}
            </Button>
          </div>
        </div>
      ) : null}

      {notice ? (
        <Text
          role={notice.tone === "error" ? "alert" : "status"}
          size="small"
          className={notice.tone === "error" ? "text-danger" : undefined}
        >
          {notice.text}{" "}
          {notice.href ? (
            <Link href={notice.href} className="text-accent underline underline-offset-4">
              Open it
            </Link>
          ) : null}
        </Text>
      ) : null}
    </section>
  );
}

function ProposalCard({
  proposal,
  state,
  actions,
  onDone,
  onFail,
}: {
  proposal: AiProposal;
  state?: "accepted" | "rejected";
  actions: AskTheMirrorActions;
  onDone: (outcome: "accepted" | "rejected", notice: Notice) => void;
  onFail: (code: string, message: string, unauthenticated?: boolean) => void;
}) {
  const [title, setTitle] = useState(proposal.content.title);
  const [description, setDescription] = useState(proposal.content.description);
  const [pending, setPending] = useState(false);
  const hasInferred = proposal.content.claims.some((c) => c.kind === "inferred");
  const idBase = `proposal-${proposal.id}`;

  async function accept() {
    setPending(true);
    const body: { title?: string; description?: string; expected_version?: number } = {};
    if (title !== proposal.content.title) body.title = title;
    if (description !== proposal.content.description) body.description = description;
    if (proposal.existing_card) body.expected_version = proposal.existing_card.version;
    try {
      const r = await actions.accept(proposal.id, body);
      if (r.ok) {
        const same = proposal.existing_card?.id === r.data.card.id;
        onDone("accepted", {
          tone: "ok",
          text: same ? aiCopy.ask.accepted : aiCopy.ask.acceptedNew,
          href: same ? undefined : `/app/studio/${r.data.card.id}`,
        });
      } else onFail(r.code, r.message, r.unauthenticated);
    } catch {
      onFail("generic", aiCopy.ask.errors.generic);
    } finally {
      setPending(false);
    }
  }

  async function reject() {
    setPending(true);
    try {
      const r = await actions.reject(proposal.id);
      if (r.ok) onDone("rejected", { tone: "ok", text: aiCopy.ask.rejectedDone });
      else onFail(r.code, r.message, r.unauthenticated);
    } catch {
      onFail("generic", aiCopy.ask.errors.generic);
    } finally {
      setPending(false);
    }
  }

  return (
    <article
      aria-labelledby={`${idBase}-h`}
      className="grid gap-4 rounded-card border border-border-strong bg-surface p-4 md:grid-cols-[minmax(0,14rem)_1fr]"
    >
      <div className="mx-auto w-full max-w-[14rem]">
        <CardView content={{ ...proposal.content, title, description }} />
      </div>
      <div className="grid content-start gap-3">
        <Text size="small" tone="muted">
          {aiCopy.ask.proposedBy(proposal.provider, proposal.model)}
        </Text>
        <Heading as="h3" size="subheading" id={`${idBase}-h`}>
          {aiCopy.ask.mirror}
        </Heading>
        {proposal.baseline ? (
          <Text size="small" tone="muted">
            {aiCopy.ask.standard}: {proposal.baseline.title}
          </Text>
        ) : null}
        {hasInferred ? (
          <Text size="small" tone="muted">
            {aiCopy.ask.inferredNote}
          </Text>
        ) : null}
        {state ? (
          <Text role="status" className="font-medium">
            {state === "accepted" ? "Kept." : "Discarded."}
          </Text>
        ) : (
          <>
            <Input
              label={aiCopy.ask.editTitle}
              value={title}
              maxLength={60}
              onChange={(e) => setTitle(e.target.value)}
            />
            <div className="flex flex-col gap-1.5">
              <label htmlFor={`${idBase}-d`} className="text-sm font-medium text-text">
                {aiCopy.ask.editDescription}
              </label>
              <textarea
                id={`${idBase}-d`}
                value={description}
                rows={3}
                maxLength={240}
                onChange={(e) => setDescription(e.target.value)}
                className="rounded-card border border-border-strong bg-bg-deep p-3 text-text focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
              />
            </div>
            <div className="flex flex-wrap gap-3">
              <Button onClick={() => void accept()} disabled={pending}>
                {aiCopy.ask.accept}
              </Button>
              <Button variant="ghost" onClick={() => void reject()} disabled={pending}>
                {aiCopy.ask.reject}
              </Button>
            </div>
          </>
        )}
      </div>
    </article>
  );
}
