import { Container, EmptyState, Eyebrow, Heading, Section, Stack, Text } from "@untold/ui";
import type { Metadata } from "next";
import Link from "next/link";
import { failureView } from "@/components/ApiFailure";
import { DiscoverCard } from "@/components/social/DiscoverCard";
import { socialCopy as copy } from "@/copy/social";
import { api } from "@/lib/api/client";

export const metadata: Metadata = { title: "Discover" };
export const dynamic = "force-dynamic";

const link =
  "text-accent underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent";

export default async function DiscoverPage() {
  let items, state;
  try {
    [items, state] = await Promise.all([api.discover(), api.getPublishState()]);
  } catch (error) {
    return failureView(error, "/app/discover");
  }
  const canAct = state.published;
  const anyShared = items.some((i) => i.shared_count > 0);
  return (
    <Section className="pt-10 sm:pt-14">
      <Container>
        <Stack gap="lg">
          <Stack gap="sm">
            <Eyebrow>{copy.discover.eyebrow}</Eyebrow>
            <Heading as="h1" size="title">
              {copy.discover.title}
            </Heading>
            <Text tone="muted" className="max-w-2xl">
              {copy.discover.lead}
            </Text>
          </Stack>
          {!canAct ? (
            <div role="note" className="rounded-card border border-accent-2 bg-surface p-4">
              <Text>{copy.discover.needsPage}</Text>
              <Link
                href="/app/publish"
                className={`mt-2 inline-flex min-h-11 items-center ${link}`}
              >
                {copy.discover.publishLink}
              </Link>
            </div>
          ) : null}
          {items.length > 0 && !anyShared ? (
            <div role="note" className="rounded-card border border-border bg-surface p-4">
              <Text size="small" tone="muted">
                {copy.discover.matchesTip}
              </Text>
              <Link
                href="/app/identity"
                className={`mt-1 inline-flex min-h-11 items-center ${link}`}
              >
                {copy.discover.identityLink}
              </Link>
            </div>
          ) : null}
          {items.length === 0 ? (
            <EmptyState title={copy.discover.empty.title} description={copy.discover.empty.body} />
          ) : (
            <ul aria-label="People you may want to meet" className="grid gap-6 lg:grid-cols-2">
              {items.map((item) => (
                <DiscoverCard key={item.handle} item={item} canAct={canAct} />
              ))}
            </ul>
          )}
        </Stack>
      </Container>
    </Section>
  );
}
