import { ButtonLink, Container, Eyebrow, Heading, Section, Stack, Text } from "@untold/ui";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { failureView } from "@/components/ApiFailure";
import { VisibilityBadge } from "@/components/identity/AttributeCard";
import { identityCopy } from "@/copy/haunted";
import { ApiError, api } from "@/lib/api/client";
import { identityBasisLabel } from "@/lib/extraction/format";

export const metadata: Metadata = { title: "Identity version" };
export const dynamic = "force-dynamic";

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export default async function SnapshotPage({
  params,
}: {
  params: Promise<{ snapshotId: string }>;
}) {
  const { snapshotId } = await params;
  if (!UUID.test(snapshotId)) notFound();
  let snapshot;
  try {
    snapshot = await api.getSnapshot(snapshotId);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) notFound();
    return failureView(error, `/app/identity/versions/${snapshotId}`);
  }
  return (
    <Section className="pt-12 sm:pt-16">
      <Container>
        <Stack gap="lg">
          <Stack gap="sm" className="max-w-2xl">
            <Eyebrow>Saved version</Eyebrow>
            <Heading as="h1" size="title">
              Version {snapshot.version}
            </Heading>
            <Text tone="muted">
              Frozen at change {snapshot.revision}. This copy never changes. Visibility shown is
              what it was then; it is not a publication.
            </Text>
            <Text size="small" tone="muted">
              Fingerprint {snapshot.content_hash.slice(0, 12)}
            </Text>
          </Stack>
          <ul className="grid gap-3 md:grid-cols-2">
            {snapshot.content.attributes.map((e) => (
              <li key={e.id} className="rounded-card border border-border p-3">
                <div className="flex flex-wrap gap-2">
                  <VisibilityBadge visibility={e.visibility} />
                  <span className="text-xs text-muted">
                    {identityBasisLabel(e.basis)}
                    {e.edited ? ", edited by you" : ""}
                  </span>
                </div>
                <Heading as="h2" size="subheading" className="mt-2">
                  {e.label}
                </Heading>
                <Text className="mt-1">{e.value}</Text>
                <Text size="small" tone="muted" className="mt-1">
                  {identityCopy.sections[e.origin].title}
                </Text>
              </li>
            ))}
          </ul>
          <div>
            <ButtonLink href="/app/identity/versions" linkComponent={Link} variant="secondary">
              Back to versions
            </ButtonLink>
          </div>
        </Stack>
      </Container>
    </Section>
  );
}
