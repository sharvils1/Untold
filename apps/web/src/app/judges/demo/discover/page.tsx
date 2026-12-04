import { Container, Heading, Section, Text } from "@untold/ui";
import type { Metadata } from "next";
import Link from "next/link";
import { CostumeShowcase } from "@/components/judge-demo/CostumeShowcase";
import {
  DemoFrame,
  DemoHeader,
  DemoWorldState,
  FixtureNotice,
  PersonTile,
} from "@/components/judge-demo/DemoParts";
import { judgeDemo, lensFor } from "@/copy/judge-demo";
import {
  demoHref,
  displayName,
  loadDemoCommunity,
  reasonsFor,
  threads,
  type DemoPerson,
} from "@/lib/judge/demo-world";

export const metadata: Metadata = {
  title: "Discoveries: the demo world",
  robots: { index: false, follow: true },
};
export const dynamic = "force-dynamic";

const link =
  "text-accent underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent";

export default async function DemoDiscoverPage({
  searchParams,
}: {
  searchParams: Promise<{ path?: string | string[] }>;
}) {
  const { slug, lens } = lensFor((await searchParams).path);
  const world = await loadDemoCommunity();
  const fromFixture = world.source !== "api";
  const byHandle = new Map(world.people.map((p) => [p.handle, p]));
  const perspective = byHandle.get(lens.perspective)?.profile;
  const featured = lens.featured.flatMap((h) => byHandle.get(h) ?? []);
  const rest = world.people.filter((p) => !lens.featured.includes(p.handle));
  const reasons = (p: DemoPerson) =>
    perspective && p.handle !== lens.perspective ? reasonsFor(perspective, p.profile) : [];
  const linked = threads(world.people).slice(0, 12);
  const name = (handle: string) => {
    const p = byHandle.get(handle);
    return p ? displayName(p.profile) : `@${handle}`;
  };
  const circles = judgeDemo.circles;

  return (
    <DemoFrame path={slug}>
      <DemoHeader
        eyebrow="Public demo, read-only"
        title={lens.discoverTitle}
        lead={lens.discoverLead}
      />
      <CostumeShowcase path={slug} />
      {fromFixture ? <FixtureNotice /> : null}
      {world.people.length === 0 ? (
        <DemoWorldState world={world} />
      ) : (
        <>
          {featured.length > 0 ? (
            <Section className="pt-0 sm:pt-0" aria-labelledby="featured-title">
              <Container>
                <Heading as="h2" size="heading" id="featured-title">
                  {lens.featuredHeading}
                </Heading>
                <ul className="mt-6 grid gap-4 md:grid-cols-2">
                  {featured.map((p) => (
                    <PersonTile
                      key={p.handle}
                      profile={p.profile}
                      path={slug}
                      reasons={reasons(p)}
                      source={p.source}
                    />
                  ))}
                </ul>
              </Container>
            </Section>
          ) : null}
          <Section className="pt-0 sm:pt-0" aria-labelledby="everyone-title">
            <Container>
              <Heading as="h2" size="heading" id="everyone-title">
                Everyone else in the demo world
              </Heading>
              {perspective ? (
                <Text tone="muted" size="small" className="mt-1">
                  Reasons are read from {displayName(perspective)}&rsquo;s published page.
                </Text>
              ) : null}
              <ul className="mt-6 grid gap-4 md:grid-cols-2 lg:grid-cols-3">
                {rest.map((p) => (
                  <PersonTile
                    key={p.handle}
                    profile={p.profile}
                    path={slug}
                    reasons={reasons(p)}
                    source={p.source}
                  />
                ))}
              </ul>
              {world.absent.length > 0 ? (
                <Text tone="muted" size="small" className="mt-6">
                  {world.absent.length} of the demo people are not published on this server, so they
                  are not shown.
                </Text>
              ) : null}
            </Container>
          </Section>
          {linked.length > 0 ? (
            <Section className="pt-0 sm:pt-0" aria-labelledby="threads-title">
              <Container>
                <Heading as="h2" size="heading" id="threads-title">
                  Threads that connect people
                </Heading>
                <Text tone="muted" size="small" className="mt-1">
                  Statements and interests that several people published.
                </Text>
                <ul className="mt-6 grid gap-3 md:grid-cols-2">
                  {linked.map((t) => (
                    <li key={t.key} className="rounded-card border border-border bg-surface p-4">
                      <p className="font-display text-lg">
                        {t.label} <span className="text-sm text-muted">({t.detail})</span>
                      </p>
                      <p className="mt-1 text-sm">
                        {t.handles.map((h, i) => (
                          <span key={h}>
                            {i > 0 ? ", " : ""}
                            <Link href={demoHref(`people/${h}`, slug)} className={link}>
                              {name(h)}
                            </Link>
                          </span>
                        ))}
                      </p>
                    </li>
                  ))}
                </ul>
              </Container>
            </Section>
          ) : null}
        </>
      )}
      {world.people.length > 0 && !fromFixture ? (
        <Section className="pt-0 sm:pt-0" id="circles" aria-labelledby="circles-title">
          <Container>
            <Heading as="h2" size="heading" id="circles-title" className="scroll-mt-20">
              Circles in the demo world
            </Heading>
            <Text tone="muted" size="small" className="mt-1">
              As seeded. Public Circles open to anyone. A private Circle asks its owner, and its
              members are shown here because these people are fictional.
            </Text>
            <ul className="mt-6 grid gap-4 md:grid-cols-2">
              {circles.map((c) => (
                <li key={c.name} className="rounded-card border border-border bg-surface p-5">
                  <p className="flex flex-wrap items-center gap-2">
                    <span className="font-display text-lg">{c.name}</span>
                    <span className="rounded-pill border border-border-strong px-3 py-0.5 text-xs text-muted">
                      {c.visibility === "public" ? "Public Circle" : "Private Circle, by request"}
                    </span>
                  </p>
                  <p className="mt-1 text-sm text-muted">{c.description}</p>
                  <p className="mt-3 text-sm">
                    Owner:{" "}
                    <Link href={demoHref(`people/${c.owner}`, slug)} className={link}>
                      {name(c.owner)}
                    </Link>
                  </p>
                  <p className="mt-1 text-sm text-muted">
                    {c.members.length} members
                    {c.pending.length > 0 ? `, ${c.pending.length} waiting for an answer` : ""}
                  </p>
                  <p className="mt-2 text-sm">
                    {c.members.map((h, i) => (
                      <span key={h}>
                        {i > 0 ? ", " : ""}
                        <Link href={demoHref(`people/${h}`, slug)} className={link}>
                          {name(h)}
                        </Link>
                      </span>
                    ))}
                  </p>
                </li>
              ))}
            </ul>
          </Container>
        </Section>
      ) : null}
    </DemoFrame>
  );
}
