import { ButtonLink, Container, Eyebrow, Heading, Section, Stack, Text } from "@untold/ui";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { failureView } from "@/components/ApiFailure";
import { badge } from "@/components/identity/AttributeCard";
import { CardControls } from "@/components/studio/CardControls";
import { CardViewer } from "@/components/studio/CardViewer";
import { CardBadges } from "@/components/studio/GalleryCard";
import { AskTheMirror } from "@/components/studio/AskTheMirror";
import { aiCopy } from "@/copy/ai";
import { studioCopy } from "@/copy/haunted";
import { ApiError, api } from "@/lib/api/client";
import type { CardClaimProvenance, CardRecord } from "@/lib/api/types";
import { deleteAction, editAction, regenerateAction } from "../actions";
import {
  acceptProposalAction,
  createProposalsAction,
  previewProposalsAction,
  rejectProposalAction,
} from "../ai-actions";

export const metadata: Metadata = { title: "Card" };
export const dynamic = "force-dynamic";

const when = (iso: string) =>
  new Date(iso).toLocaleString("en-GB", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: "UTC",
  }) + " UTC";

export default async function CardPage({
  params,
  searchParams,
}: {
  params: Promise<{ cardId: string }>;
  searchParams: Promise<{ revision?: string }>;
}) {
  const { cardId } = await params;
  const { revision } = await searchParams;
  let card: CardRecord;
  let provenance: CardClaimProvenance[];
  let revisions;
  let identityRevision: number;
  try {
    [card, provenance, revisions, identityRevision] = await Promise.all([
      api.getCard(cardId),
      api.getCardProvenance(cardId).then((p) => p.claims),
      api.getCardRevisions(cardId),
      api.getIdentity().then((i) => i.revision),
    ]);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) notFound();
    return failureView(error, `/app/studio/${cardId}`);
  }

  // An older revision can be looked at, read-only.
  const wanted = revision ? Number(revision) : card.revision;
  const viewing = wanted !== card.revision;
  let content = card.content;
  if (viewing) {
    try {
      content = (await api.getCardRevision(cardId, wanted)).content;
    } catch (error) {
      if (error instanceof ApiError && error.status === 404) notFound();
      return failureView(error, `/app/studio/${cardId}`);
    }
  }
  const evidence = new Map(provenance.map((p) => [p.attribute_id, p]));
  // The deterministic card is always shown. If AI wording is off or unreadable, only its entry
  // point is replaced by an honest note.
  let aiAvailable = false;
  try {
    aiAvailable = (await api.getAiStatus()).text.available;
  } catch {
    aiAvailable = false;
  }
  const source = (s: string) =>
    s === "user" ? studioCopy.written : s === "ai" ? aiCopy.ask.mirror : studioCopy.engine;

  return (
    <Section className="pt-10 sm:pt-14">
      <Container>
        <Stack gap="lg">
          <nav aria-label="Breadcrumb">
            <Link
              href="/app/studio"
              className="inline-flex min-h-11 items-center text-accent underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
            >
              All cards
            </Link>
          </nav>

          <div className="grid gap-10 lg:grid-cols-[minmax(0,34rem)_1fr]">
            <div className="lg:sticky lg:top-6 lg:self-start">
              <CardViewer content={content} />
            </div>

            <Stack gap="lg">
              <Stack gap="sm">
                <Eyebrow>Card</Eyebrow>
                <Heading as="h1" size="title">
                  {content.title}
                </Heading>
                <Text tone="muted">{content.description}</Text>
                <CardBadges card={card} />
                <Text size="small" tone="muted">
                  {studioCopy.private}
                </Text>
              </Stack>

              {viewing ? (
                <div
                  role="status"
                  className="rounded-card border border-border-strong bg-surface p-4"
                >
                  <Text>
                    You are looking at revision {wanted}, read-only. It was kept exactly as it was.
                  </Text>
                  <ButtonLink
                    href={`/app/studio/${cardId}`}
                    linkComponent={Link}
                    variant="secondary"
                    className="mt-3"
                  >
                    Back to the current card
                  </ButtonLink>
                </div>
              ) : null}

              {!viewing && card.freshness === "outdated" ? (
                <div role="status" className="rounded-card border border-accent-2 bg-surface p-4">
                  <Heading as="h2" size="subheading">
                    {studioCopy.outdated}
                  </Heading>
                  <Text size="small" className="mt-1">
                    {studioCopy.outdatedHelp}
                  </Text>
                </div>
              ) : null}

              <section aria-labelledby="claims-title">
                <Heading as="h2" size="heading" id="claims-title">
                  What this card says
                </Heading>
                <Text tone="muted" size="small" className="mt-1 max-w-2xl">
                  Only these statements from your identity. The evidence is shown to you and no one
                  else.
                </Text>
                <ul className="mt-4 grid gap-4">
                  {content.claims.map((claim) => {
                    const p = evidence.get(claim.attribute_id);
                    const state = viewing ? null : card.claim_states[claim.attribute_id];
                    return (
                      <li
                        key={claim.attribute_id}
                        className="rounded-card border border-border bg-surface p-4"
                      >
                        <div className="flex flex-wrap items-center gap-2">
                          <span
                            className={`${badge} ${claim.kind === "inferred" ? "border-accent-2 text-accent-2" : "border-accent text-accent-strong"}`}
                          >
                            {studioCopy.kinds[claim.kind]}
                          </span>
                          {state && state !== "current" ? (
                            <span className={`${badge} border-accent-2 text-accent-2`}>
                              {studioCopy.claimState[state]}
                            </span>
                          ) : null}
                        </div>
                        <Heading as="h3" size="subheading" className="mt-3">
                          {claim.label}
                        </Heading>
                        <Text className="mt-1">{claim.value}</Text>
                        {p && p.state !== "removed" ? (
                          <details className="mt-3">
                            <summary className="inline-flex min-h-11 cursor-pointer items-center text-accent underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent">
                              Where this came from
                            </summary>
                            <div className="mt-2 grid gap-3">
                              {p.sources.length === 0 ? (
                                <Text size="small" tone="muted">
                                  {p.support === "authored"
                                    ? "You wrote this yourself."
                                    : "Its source is no longer available. The statement stays because you confirmed it."}
                                </Text>
                              ) : (
                                p.sources.map((s, i) => (
                                  <div key={i} className="rounded-card border border-border p-3">
                                    <Text size="small" tone="muted">
                                      {s.state === "available"
                                        ? `From ${s.provider ?? "an assistant"}`
                                        : s.state === "rejected"
                                          ? "A source you rejected"
                                          : "A source that was deleted"}
                                    </Text>
                                    {s.evidence.map((e, j) => (
                                      <Text key={j} size="small" className="mt-1">
                                        <span className="text-muted">{e.kind}: </span>
                                        {e.text}
                                      </Text>
                                    ))}
                                  </div>
                                ))
                              )}
                            </div>
                          </details>
                        ) : null}
                      </li>
                    );
                  })}
                </ul>
              </section>

              <section aria-labelledby="made-title">
                <Heading as="h2" size="heading" id="made-title">
                  How it was made
                </Heading>
                <dl className="mt-3 grid max-w-xl grid-cols-[auto_1fr] gap-x-6 gap-y-2 text-sm">
                  <dt className="text-muted">Title</dt>
                  <dd>{source(content.title_source)}</dd>
                  <dt className="text-muted">Description</dt>
                  <dd>{source(content.description_source)}</dd>
                  <dt className="text-muted">Look</dt>
                  <dd>
                    {content.art.source === "user" ? "Chosen by you" : "Chosen by the mirror"}:{" "}
                    {content.art.palette}, {content.art.motif}, {content.art.composition}
                  </dd>
                  {!viewing && card.provenance ? (
                    <>
                      <dt className="text-muted">Wording</dt>
                      <dd>
                        {aiCopy.ask.proposedBy(card.provenance.provider, card.provenance.model)}
                      </dd>
                    </>
                  ) : null}
                  <dt className="text-muted">Identity version</dt>
                  <dd>
                    {card.identity_revision}
                    {card.snapshot_id ? ", matches a version you saved" : ""}
                  </dd>
                  <dt className="text-muted">Why this look</dt>
                  <dd>{content.art.rationale}</dd>
                </dl>
              </section>

              <section aria-labelledby="history-title">
                <Heading as="h2" size="heading" id="history-title">
                  History
                </Heading>
                <ol className="mt-3 grid gap-2">
                  {revisions.map((r) => (
                    <li key={r.revision} className="flex flex-wrap items-center gap-x-4 gap-y-1">
                      <Link
                        href={
                          r.revision === card.revision
                            ? `/app/studio/${cardId}`
                            : `/app/studio/${cardId}?revision=${r.revision}`
                        }
                        aria-current={r.revision === wanted ? "true" : undefined}
                        className="inline-flex min-h-11 items-center text-accent underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
                      >
                        Revision {r.revision}
                      </Link>
                      <Text size="small" tone="muted">
                        {r.origin}, {when(r.created_at)}, identity version {r.identity_revision}
                      </Text>
                    </li>
                  ))}
                </ol>
              </section>

              {!viewing ? (
                <AskTheMirror
                  card={card}
                  available={aiAvailable}
                  actions={{
                    preview: previewProposalsAction,
                    create: createProposalsAction,
                    accept: acceptProposalAction,
                    reject: rejectProposalAction,
                  }}
                />
              ) : null}

              {!viewing ? (
                <CardControls
                  card={card}
                  identityRevision={identityRevision}
                  edit={editAction}
                  regenerate={regenerateAction}
                  remove={deleteAction}
                />
              ) : null}
            </Stack>
          </div>
        </Stack>
      </Container>
    </Section>
  );
}
