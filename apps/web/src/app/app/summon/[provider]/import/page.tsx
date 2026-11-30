import { ButtonLink, Container, Eyebrow, Heading, Section, Stack, Text } from "@untold/ui";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound, redirect } from "next/navigation";
import { failureView } from "@/components/ApiFailure";
import { ImportPanel } from "@/components/import/ImportPanel";
import { importCopy } from "@/copy/haunted";
import { api } from "@/lib/api/client";
import { importResponseAction } from "./actions";

export const metadata: Metadata = { title: "Bring the answer back" };
export const dynamic = "force-dynamic";

export default async function ImportPage({ params }: { params: Promise<{ provider: string }> }) {
  const { provider } = await params;
  const path = `/app/summon/${encodeURIComponent(provider)}/import`;
  let me, providers;
  try {
    [me, providers] = await Promise.all([api.getMe(), api.getProviders()]);
  } catch (error) {
    return failureView(error, path);
  }
  const found = providers.find((p) => p.id === provider);
  if (!found) notFound();
  if (!me.onboarded_at) redirect("/app/onboarding");

  return (
    <Section className="pt-12 sm:pt-16">
      <Container>
        <Stack gap="lg">
          <Stack gap="sm" className="max-w-2xl">
            <Eyebrow>{importCopy.eyebrow}</Eyebrow>
            <Heading as="h1" size="title">
              {importCopy.title}
            </Heading>
            <Text tone="muted" size="lead">
              {importCopy.lead}
            </Text>
          </Stack>
          <ImportPanel
            provider={found.id}
            providerLabel={found.label}
            importResponse={importResponseAction}
          />
          <div>
            <ButtonLink href={`/app/summon/${found.id}`} linkComponent={Link} variant="secondary">
              Back to the prompt
            </ButtonLink>
          </div>
        </Stack>
      </Container>
    </Section>
  );
}
