import {
  ButtonLink,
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
import { CardBadges, GalleryCard } from "@/components/studio/GalleryCard";
import { CardView } from "@/components/studio/CardView";
import { GenerateCards } from "@/components/studio/GenerateCards";
import { aiCopy } from "@/copy/ai";
import { studioCopy } from "@/copy/haunted";
import { api } from "@/lib/api/client";
import { generateAction } from "./actions";

export const metadata: Metadata = { title: "Expression Studio" };
export const dynamic = "force-dynamic";

export default async function StudioPage() {
  let list;
  try {
    list = await api.getCards();
  } catch (error) {
    return failureView(error, "/app/studio");
  }
  const [stage, ...rest] = list.cards;
  const ready = list.eligible_count >= list.minimum;

  return (
    <Section className="relative isolate overflow-hidden pt-12 sm:pt-16">
      <div
        aria-hidden="true"
        className="untold-fog pointer-events-none absolute inset-0 -z-10 opacity-70"
      />
      <Container>
        <Stack gap="lg">
          <Stack gap="sm" className="max-w-2xl">
            <Eyebrow>{studioCopy.eyebrow}</Eyebrow>
            <Heading as="h1" size="title">
              {studioCopy.title}
            </Heading>
            <Text tone="muted" size="lead">
              {studioCopy.lead}
            </Text>
            <div>
              <ButtonLink href="/app/studio/avatars" linkComponent={Link} variant="secondary">
                {aiCopy.avatars.link}
              </ButtonLink>
            </div>
          </Stack>

          {!ready ? (
            <EmptyState
              title={studioCopy.insufficient.title}
              description={`${studioCopy.insufficient.text} You have kept ${list.eligible_count} so far.`}
              action={
                <div className="flex flex-wrap justify-center gap-3">
                  <ButtonLink href="/app/reconcile" linkComponent={Link}>
                    {studioCopy.insufficient.compare}
                  </ButtonLink>
                  <ButtonLink href="/app/identity" linkComponent={Link} variant="secondary">
                    {studioCopy.insufficient.write}
                  </ButtonLink>
                </div>
              }
            />
          ) : null}

          {ready && !stage ? (
            <EmptyState
              title={studioCopy.none.title}
              description={studioCopy.none.text}
              action={
                <GenerateCards
                  identityRevision={list.identity_revision}
                  label={studioCopy.generate}
                  generate={generateAction}
                />
              }
            />
          ) : null}

          {stage ? (
            <section
              aria-labelledby="stage-title"
              className="grid items-center gap-8 md:grid-cols-[minmax(0,26rem)_1fr]"
            >
              <div className="untold-rise mx-auto w-full max-w-sm">
                <Link
                  href={`/app/studio/${stage.id}`}
                  aria-label={`Open the card ${stage.content.title}`}
                  className="block rounded-card shadow-[0_40px_90px_-30px_var(--purple)] focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-accent"
                >
                  <CardView content={stage.content} />
                </Link>
              </div>
              <Stack gap="sm">
                <Eyebrow>Newest reflection</Eyebrow>
                <Heading as="h2" size="heading" id="stage-title">
                  {stage.content.title}
                </Heading>
                <Text tone="muted">{stage.content.description}</Text>
                <CardBadges card={stage} />
                <div>
                  <ButtonLink href={`/app/studio/${stage.id}`} linkComponent={Link}>
                    Open this card
                  </ButtonLink>
                </div>
              </Stack>
            </section>
          ) : null}

          {rest.length > 0 ? (
            <section aria-labelledby="gallery-title">
              <Heading as="h2" size="heading" id="gallery-title">
                More reflections
              </Heading>
              <ul className="mt-6 grid gap-8 sm:grid-cols-2 lg:grid-cols-3">
                {rest.map((card) => (
                  <li key={card.id}>
                    <GalleryCard card={card} />
                  </li>
                ))}
              </ul>
            </section>
          ) : null}

          {ready && stage ? (
            <section aria-labelledby="more-title" className="grid gap-2">
              <Heading as="h2" size="heading" id="more-title">
                Make more
              </Heading>
              <Text tone="muted" size="small" className="max-w-2xl">
                {list.cards.length >= list.limit
                  ? studioCopy.limit
                  : "Looks at your identity again and makes cards for anything new. Cards you already have are left alone."}
              </Text>
              {list.cards.length < list.limit ? (
                <GenerateCards
                  identityRevision={list.identity_revision}
                  label={studioCopy.generateMore}
                  generate={generateAction}
                />
              ) : null}
            </section>
          ) : null}
        </Stack>
      </Container>
    </Section>
  );
}
