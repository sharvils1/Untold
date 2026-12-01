import { ButtonLink, Card, Container, Eyebrow, Heading, Section, Stack, Text } from "@untold/ui";
import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";
import { failureView } from "@/components/ApiFailure";
import { api } from "@/lib/api/client";

export const metadata: Metadata = { title: "Your reflection" };
export const dynamic = "force-dynamic";

export default async function AppHome() {
  let me, interests, imports;
  try {
    [me, interests, imports] = await Promise.all([
      api.getMe(),
      api.getInterests(),
      api.getImports(),
    ]);
  } catch (error) {
    return failureView(error, "/app");
  }
  if (!me.onboarded_at) redirect("/app/onboarding");

  const labels = new Map(interests.map((i) => [i.id, i.label]));
  return (
    <Section className="pt-12 sm:pt-16">
      <Container>
        <Stack gap="lg">
          <Stack gap="sm">
            <Eyebrow>Your reflection</Eyebrow>
            <Heading as="h1" size="title">
              {me.display_name}
            </Heading>
            {me.introduction ? (
              <Text tone="muted" size="lead">
                {me.introduction}
              </Text>
            ) : null}
          </Stack>
          <div className="grid gap-6 md:grid-cols-2">
            <Card>
              <Heading as="h2" size="subheading">
                Your profile
              </Heading>
              <Text tone="muted" size="small" className="mt-2">
                Private. Only you can see this.
              </Text>
              <Text className="mt-4">
                {me.interests.length
                  ? me.interests.map((id) => labels.get(id) ?? id).join(", ")
                  : "No interests chosen yet."}
              </Text>
              <div className="mt-6 flex flex-wrap gap-3">
                <ButtonLink href="/app/onboarding" linkComponent={Link} variant="secondary">
                  Edit profile
                </ButtonLink>
                <ButtonLink href="/app/account" linkComponent={Link} variant="secondary">
                  Account
                </ButtonLink>
              </div>
            </Card>
            <Card tone="raised">
              <Heading as="h2" size="subheading">
                Next: summon your assistants
              </Heading>
              <Text tone="muted" size="small" className="mt-2">
                Choose an assistant, copy a personalised prompt, and let it describe what it knows
                about you.
              </Text>
              <div className="mt-6">
                <ButtonLink href="/app/summon" linkComponent={Link}>
                  Choose an assistant
                </ButtonLink>
              </div>
            </Card>
            {imports.length > 0 ? (
              <Card className="md:col-span-2">
                <Heading as="h2" size="subheading">
                  Your discoveries
                </Heading>
                <Text tone="muted" size="small" className="mt-2">
                  {imports.length} repl{imports.length === 1 ? "y" : "ies"} brought back.{" "}
                  {imports.some((i) => !i.complete) ? "At least one is incomplete." : ""}
                </Text>
                <div className="mt-6">
                  <ButtonLink href="/app/review" linkComponent={Link}>
                    Review discoveries
                  </ButtonLink>
                </div>
              </Card>
            ) : null}
          </div>
        </Stack>
      </Container>
    </Section>
  );
}
