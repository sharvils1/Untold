import { Card, Container, Eyebrow, Heading, Section, Stack, Text } from "@untold/ui";
import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";
import { failureView } from "@/components/ApiFailure";
import { summon } from "@/copy/haunted";
import { api } from "@/lib/api/client";

export const metadata: Metadata = { title: "Summon" };
export const dynamic = "force-dynamic";

export default async function SummonPage() {
  let me, providers;
  try {
    [me, providers] = await Promise.all([api.getMe(), api.getProviders()]);
  } catch (error) {
    return failureView(error, "/app/summon");
  }
  if (!me.onboarded_at) redirect("/app/onboarding");

  return (
    <Section className="pt-12 sm:pt-16">
      <Container>
        <Stack gap="lg">
          <Stack gap="sm" className="max-w-2xl">
            <Eyebrow>{summon.eyebrow}</Eyebrow>
            <Heading as="h1" size="title">
              {summon.title}
            </Heading>
            <Text tone="muted" size="lead">
              {summon.lead}
            </Text>
          </Stack>
          <ul className="grid gap-4 sm:grid-cols-2">
            {providers.map((p) => (
              <li key={p.id}>
                <Link
                  href={`/app/summon/${p.id}`}
                  className="group block h-full rounded-card focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-accent"
                >
                  <Card className="h-full transition-colors duration-200 group-hover:border-accent">
                    <Heading as="h2" size="subheading">
                      {p.label}
                    </Heading>
                    <Text tone="muted" size="small" className="mt-2">
                      {p.summary}
                    </Text>
                  </Card>
                </Link>
              </li>
            ))}
          </ul>
        </Stack>
      </Container>
    </Section>
  );
}
