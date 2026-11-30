import {
  ButtonLink,
  Card,
  Container,
  Eyebrow,
  Heading,
  PromptCopyBlock,
  Section,
  Stack,
  Text,
} from "@untold/ui";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound, redirect } from "next/navigation";
import { failureView } from "@/components/ApiFailure";
import { summon } from "@/copy/haunted";
import { ApiError, api } from "@/lib/api/client";

export const metadata: Metadata = { title: "Your prompt" };
export const dynamic = "force-dynamic";

export default async function ProviderPromptPage({
  params,
}: {
  params: Promise<{ provider: string }>;
}) {
  const { provider } = await params;
  const path = `/app/summon/${encodeURIComponent(provider)}`;
  let providers;
  try {
    providers = await api.getProviders();
  } catch (error) {
    return failureView(error, path);
  }
  if (!providers.some((p) => p.id === provider)) notFound();

  let result;
  try {
    result = await api.getPrompt(provider);
  } catch (error) {
    if (error instanceof ApiError && error.code === "onboarding_required") {
      redirect("/app/onboarding");
    }
    return failureView(error, path);
  }

  const included = [
    "your display name",
    ...(result.includes.introduction ? ["your introduction"] : []),
    ...(result.includes.interests.length
      ? [`your interests (${result.includes.interests.join(", ")})`]
      : []),
  ];

  return (
    <Section className="pt-12 sm:pt-16">
      <Container>
        <Stack gap="lg">
          <Stack gap="sm" className="max-w-2xl">
            <Eyebrow>{summon.promptEyebrow}</Eyebrow>
            <Heading as="h1" size="title">
              {result.provider_label}
            </Heading>
            <Text tone="muted" size="lead">
              {summon.promptLead}
            </Text>
          </Stack>
          <Card>
            <Heading as="h2" size="subheading">
              What this prompt contains
            </Heading>
            <Text tone="muted" size="small" className="mt-2">
              It includes {included.join(", ")}. Nothing else about you is added, and nothing is
              sent anywhere until you paste it yourself.
            </Text>
            <Text tone="muted" size="small" className="mt-2">
              Extraction ID <code className="text-text">{result.extraction_id}</code>. Each visit to
              this page issues a new one.
            </Text>
          </Card>
          <PromptCopyBlock
            label={`Extraction prompt for ${result.provider_label}`}
            text={result.prompt}
          />
          <Text tone="muted" size="small" className="max-w-2xl">
            {summon.next}
          </Text>
          <div className="flex flex-wrap gap-3">
            <ButtonLink
              href={`/app/summon/${result.provider}/import`}
              linkComponent={Link}
              size="lg"
            >
              {summon.importCta}
            </ButtonLink>
            <ButtonLink href="/app/summon" linkComponent={Link} variant="secondary" size="lg">
              Choose a different assistant
            </ButtonLink>
          </div>
        </Stack>
      </Container>
    </Section>
  );
}
