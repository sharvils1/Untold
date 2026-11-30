import { Container, EmptyState, Eyebrow, Heading, Section, Stack, Text } from "@untold/ui";
import type { Metadata } from "next";
import Link from "next/link";
import { failureView } from "@/components/ApiFailure";
import { CircleForm } from "@/components/social/CircleForm";
import { socialCopy as copy } from "@/copy/social";
import { api } from "@/lib/api/client";
import { createCircleAction } from "../social/actions";

export const metadata: Metadata = { title: "Circles" };
export const dynamic = "force-dynamic";

const link =
  "text-accent underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent";

export default async function CirclesPage() {
  let mine, listed, state;
  try {
    [mine, listed, state] = await Promise.all([
      api.myCircles(),
      api.discoverCircles(),
      api.getPublishState(),
    ]);
  } catch (error) {
    return failureView(error, "/app/circles");
  }
  const joined = new Set(mine.member.map((m) => m.id));
  return (
    <Section className="pt-10 sm:pt-14">
      <Container>
        <Stack gap="lg">
          <Stack gap="sm">
            <Eyebrow>{copy.circles.eyebrow}</Eyebrow>
            <Heading as="h1" size="title">
              {copy.circles.title}
            </Heading>
            <Text tone="muted" className="max-w-2xl">
              {copy.circles.lead}
            </Text>
          </Stack>

          <section aria-labelledby="mine-title" className="grid gap-3">
            <Heading as="h2" size="heading" id="mine-title">
              {copy.circles.mine}
            </Heading>
            {mine.member.length === 0 ? (
              <Text tone="muted">{copy.circles.noneMine}</Text>
            ) : (
              <ul className="grid gap-3 md:grid-cols-2">
                {mine.member.map((c) => (
                  <li key={c.id} className="rounded-card border border-border bg-surface p-4">
                    <Link href={`/app/circles/${c.id}`} className={`font-display text-lg ${link}`}>
                      {c.name}
                    </Link>
                    <Text size="small" tone="muted">
                      {copy.circles.roles[c.my_role]}, {copy.circles.members(c.member_count)},{" "}
                      {c.visibility}
                    </Text>
                  </li>
                ))}
              </ul>
            )}
            {mine.requested.length > 0 ? (
              <div>
                <Heading as="h3" size="subheading">
                  {copy.circles.requested}
                </Heading>
                <ul className="mt-2 grid gap-2">
                  {mine.requested.map((c) => (
                    <li key={c.id}>
                      <Link href={`/app/circles/${c.id}`} className={link}>
                        {c.name}
                      </Link>
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
          </section>

          <section aria-labelledby="discover-title" className="grid gap-3">
            <Heading as="h2" size="heading" id="discover-title">
              {copy.circles.discover}
            </Heading>
            {listed.length === 0 ? (
              <EmptyState title={copy.circles.noneListed} />
            ) : (
              <ul className="grid gap-3 md:grid-cols-2">
                {listed.map((c) => (
                  <li key={c.id} className="rounded-card border border-border bg-surface p-4">
                    <Link href={`/app/circles/${c.id}`} className={`font-display text-lg ${link}`}>
                      {c.name}
                      <span className="sr-only">
                        {joined.has(c.id) ? " (you are a member)" : ""}
                      </span>
                    </Link>
                    {c.description ? <Text size="small">{c.description}</Text> : null}
                    <Text size="small" tone="muted">
                      {copy.circles.members(c.member_count)}
                      {joined.has(c.id) ? ", you are in" : ""}
                    </Text>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section aria-labelledby="create-title" className="grid gap-3">
            <Heading as="h2" size="heading" id="create-title">
              {copy.circles.create}
            </Heading>
            {state.published ? (
              <CircleForm action={createCircleAction} submitLabel={copy.circles.form.create} goTo />
            ) : (
              <div role="note" className="rounded-card border border-accent-2 bg-surface p-4">
                <Text>{copy.circles.needsPage}</Text>
                <Link
                  href="/app/publish"
                  className={`mt-2 inline-flex min-h-11 items-center ${link}`}
                >
                  {copy.discover.publishLink}
                </Link>
              </div>
            )}
          </section>
        </Stack>
      </Container>
    </Section>
  );
}
