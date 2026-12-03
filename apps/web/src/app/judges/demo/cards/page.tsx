import { Container, Heading, Section, Text } from "@untold/ui";
import type { Metadata } from "next";
import Link from "next/link";
import { DemoFrame, DemoHeader, DemoWorldState } from "@/components/judge-demo/DemoParts";
import { CardView } from "@/components/studio/CardView";
import { lensFor } from "@/copy/judge-demo";
import { toRenderable } from "@/lib/public/card";
import { demoHref, displayName, loadDemoWorld } from "@/lib/judge/demo-world";

export const metadata: Metadata = {
  title: "Identity cards: the demo showcase",
  robots: { index: false, follow: true },
};
export const dynamic = "force-dynamic";

export default async function DemoCardsPage({
  searchParams,
}: {
  searchParams: Promise<{ path?: string | string[] }>;
}) {
  const { slug } = lensFor((await searchParams).path);
  const world = await loadDemoWorld();
  const withCards = world.people.filter((p) => p.profile.cards.length > 0);
  const total = withCards.reduce((n, p) => n + p.profile.cards.length, 0);
  return (
    <DemoFrame path={slug}>
      <DemoHeader
        eyebrow="Public demo, read-only"
        title="Identity cards"
        lead="Cards are drawn by a deterministic renderer from statements their owners chose to publish. The image model never writes the words on a card."
      />
      {withCards.length === 0 ? (
        <DemoWorldState world={world} />
      ) : (
        <Section className="pt-0 sm:pt-0">
          <Container>
            <Text tone="muted" size="small">
              {total} cards from {withCards.length} fictional people, as their public pages show
              them.
            </Text>
            <div className="mt-8 grid gap-12">
              {withCards.map(({ handle, profile }) => (
                <section key={handle} aria-labelledby={`cards-${handle}`}>
                  <Heading as="h2" size="subheading" id={`cards-${handle}`}>
                    <Link
                      href={demoHref(`people/${handle}`, slug)}
                      className="underline-offset-4 hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
                    >
                      {displayName(profile)}
                    </Link>{" "}
                    <span className="text-base text-muted">@{handle}</span>
                  </Heading>
                  <ul className="mt-4 grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
                    {profile.cards.map((card) => (
                      <li key={card.id}>
                        <figure className="rounded-card shadow-[0_30px_80px_-30px_var(--purple)]">
                          <CardView content={toRenderable(card)} audience="public" />
                        </figure>
                      </li>
                    ))}
                  </ul>
                </section>
              ))}
            </div>
          </Container>
        </Section>
      )}
    </DemoFrame>
  );
}
