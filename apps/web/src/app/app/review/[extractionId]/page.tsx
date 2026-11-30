import {
  ButtonLink,
  Container,
  EmptyState,
  Eyebrow,
  Heading,
  Section,
  Stack,
  Text,
} from "@untold/ui";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { failureView } from "@/components/ApiFailure";
import { ChunkProgress } from "@/components/import/ChunkProgress";
import { DeleteImport } from "@/components/review/DeleteImport";
import { DiscoveryCard } from "@/components/review/DiscoveryCard";
import { reviewCopy } from "@/copy/haunted";
import { ApiError, api } from "@/lib/api/client";
import type { Basis, Discovery } from "@/lib/api/types";
import { shortId } from "@/lib/extraction/format";
import { deleteImportAction } from "../actions";
import { decideAction } from "./actions";

export const metadata: Metadata = { title: "Reveal" };
export const dynamic = "force-dynamic";

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const ORDER: Basis[] = ["explicit", "mixed", "inferred"];

export default async function ReviewPage({
  params,
}: {
  params: Promise<{ extractionId: string }>;
}) {
  const { extractionId } = await params;
  if (!UUID.test(extractionId)) notFound();
  const path = `/app/review/${extractionId}`;
  let review, providers;
  try {
    [review, providers] = await Promise.all([api.getImport(extractionId), api.getProviders()]);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) notFound();
    return failureView(error, path);
  }
  const { extraction, discoveries, unknowns } = review;
  const providerLabel =
    providers.find((p) => p.id === extraction.provider)?.label ?? extraction.provider;

  const conflicts = new Map<string, Discovery[]>();
  discoveries
    .filter((d) => d.conflict)
    .forEach((d) => conflicts.set(d.attr_id, [...(conflicts.get(d.attr_id) ?? []), d]));
  const plain = discoveries.filter((d) => !d.conflict);

  const card = (d: Discovery) => (
    <li key={d.id}>
      <DiscoveryCard discovery={d} providerLabel={providerLabel} decide={decideAction} />
    </li>
  );

  return (
    <Section className="pt-12 sm:pt-16">
      <Container>
        <Stack gap="lg">
          <Stack gap="sm" className="max-w-2xl">
            <Eyebrow>{reviewCopy.eyebrow}</Eyebrow>
            <Heading as="h1" size="title">
              What {providerLabel} saw
            </Heading>
            <Text tone="muted" size="lead">
              {reviewCopy.lead}
            </Text>
            <Text size="small" tone="muted">
              Extraction {shortId(extraction.extraction_id)}
            </Text>
          </Stack>

          {!extraction.complete ? (
            <div role="status" className="rounded-card border border-accent-2/70 p-4">
              <Heading as="h2" size="subheading">
                This reply is incomplete
              </Heading>
              <Text size="small" className="mt-2">
                Part {extraction.missing.join(", ")} of {extraction.total} has not been pasted yet,
                so what you see below is only part of the picture.
              </Text>
              <div className="mt-3">
                <ChunkProgress status={extraction} />
              </div>
              <div className="mt-4">
                <ButtonLink href={`/app/summon/${extraction.provider}/import`} linkComponent={Link}>
                  Paste the next part
                </ButtonLink>
              </div>
            </div>
          ) : null}

          {discoveries.length === 0 ? (
            <EmptyState title={reviewCopy.empty.title} description={reviewCopy.empty.text} />
          ) : null}

          {ORDER.map((basis) => {
            const items = plain.filter((d) => d.basis === basis);
            if (items.length === 0) return null;
            const copy = reviewCopy.sections[basis];
            return (
              <section key={basis} aria-labelledby={`sec-${basis}`}>
                <Heading as="h2" size="heading" id={`sec-${basis}`}>
                  {copy.title}
                </Heading>
                <Text tone="muted" size="small" className="mt-1 max-w-2xl">
                  {copy.lead}
                </Text>
                <ul className="mt-4 grid gap-4 md:grid-cols-2">{items.map(card)}</ul>
              </section>
            );
          })}

          {conflicts.size > 0 ? (
            <section aria-labelledby="sec-conflicts">
              <Heading as="h2" size="heading" id="sec-conflicts">
                {reviewCopy.sections.conflicts.title}
              </Heading>
              <Text tone="muted" size="small" className="mt-1 max-w-2xl">
                {reviewCopy.sections.conflicts.lead}
              </Text>
              <div className="mt-4 grid gap-6">
                {[...conflicts.entries()].map(([attrId, items]) => (
                  <ul key={attrId} className="grid gap-4 md:grid-cols-2">
                    {items.map(card)}
                  </ul>
                ))}
              </div>
            </section>
          ) : null}

          <section aria-labelledby="sec-unknowns">
            <Heading as="h2" size="heading" id="sec-unknowns">
              {reviewCopy.sections.unknowns.title}
            </Heading>
            <Text tone="muted" size="small" className="mt-1 max-w-2xl">
              {reviewCopy.sections.unknowns.lead}
            </Text>
            {unknowns.length > 0 ? (
              <ul className="mt-4 list-disc space-y-1 pl-5 text-text">
                {unknowns.map((u) => (
                  <li key={u}>{u}</li>
                ))}
              </ul>
            ) : (
              <Text className="mt-4" tone="muted">
                {extraction.complete
                  ? reviewCopy.sections.unknowns.none
                  : "Unknowns are usually listed in the last part, which has not arrived yet."}
              </Text>
            )}
          </section>
          <section aria-labelledby="sec-delete" className="border-t border-border pt-6">
            <Heading as="h2" size="heading" id="sec-delete">
              Delete this import
            </Heading>
            <Text tone="muted" size="small" className="mb-4 mt-1 max-w-2xl">
              Removes this reply and everything found in it. Rejecting a single discovery above only
              hides it from your picture; deleting removes the whole import.
            </Text>
            <DeleteImport
              extractionId={extraction.extraction_id}
              providerLabel={providerLabel}
              remove={deleteImportAction}
              afterDeleteHref="/app/review"
            />
          </section>
        </Stack>
      </Container>
    </Section>
  );
}
