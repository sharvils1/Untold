import {
  ButtonLink,
  Card,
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
import { failureView } from "@/components/ApiFailure";
import { ChunkProgress } from "@/components/import/ChunkProgress";
import { DeleteImport } from "@/components/review/DeleteImport";
import { api } from "@/lib/api/client";
import { shortId } from "@/lib/extraction/format";
import { deleteImportAction } from "./actions";

export const metadata: Metadata = { title: "Your discoveries" };
export const dynamic = "force-dynamic";

export default async function ReviewIndex() {
  let imports, providers;
  try {
    [imports, providers] = await Promise.all([api.getImports(), api.getProviders()]);
  } catch (error) {
    return failureView(error, "/app/review");
  }
  const labels = new Map(providers.map((p) => [p.id, p.label]));
  return (
    <Section className="pt-12 sm:pt-16">
      <Container>
        <Stack gap="lg">
          <Stack gap="sm" className="max-w-2xl">
            <Eyebrow>Reveal</Eyebrow>
            <Heading as="h1" size="title">
              Your discoveries
            </Heading>
          </Stack>
          {imports.length > 0 ? (
            <div>
              <ButtonLink href="/app/reconcile" linkComponent={Link} variant="secondary">
                Compare your assistants
              </ButtonLink>
            </div>
          ) : null}
          {imports.length === 0 ? (
            <EmptyState
              title="Nothing has been brought back yet"
              description="Copy a prompt, run it in your assistant, and paste the reply to see what it found."
              action={
                <ButtonLink href="/app/summon" linkComponent={Link}>
                  Choose an assistant
                </ButtonLink>
              }
            />
          ) : (
            <ul className="grid gap-4 md:grid-cols-2">
              {imports.map((e) => {
                const counts = e.discovery_counts;
                return (
                  <li key={e.extraction_id}>
                    <Card className="h-full">
                      <Heading as="h2" size="subheading">
                        {labels.get(e.provider) ?? e.provider}
                      </Heading>
                      <Text size="small" tone="muted" className="mt-1">
                        Extraction {shortId(e.extraction_id)}
                      </Text>
                      <div className="mt-3">
                        <ChunkProgress status={e} />
                      </div>
                      <Text size="small" className="mt-3">
                        {counts.proposed ?? 0} to review,{" "}
                        {(counts.confirmed ?? 0) + (counts.edited ?? 0)} kept,{" "}
                        {counts.rejected ?? 0} rejected.
                        {e.complete ? "" : " The reply is incomplete."}
                      </Text>
                      <div className="mt-4 flex flex-wrap items-start gap-3">
                        <ButtonLink href={`/app/review/${e.extraction_id}`} linkComponent={Link}>
                          Open
                        </ButtonLink>
                        <DeleteImport
                          extractionId={e.extraction_id}
                          providerLabel={labels.get(e.provider) ?? e.provider}
                          remove={deleteImportAction}
                        />
                      </div>
                    </Card>
                  </li>
                );
              })}
            </ul>
          )}
        </Stack>
      </Container>
    </Section>
  );
}
