import Link from "next/link";
import {
  ButtonLink,
  Card,
  Container,
  EmptyState,
  Eyebrow,
  Heading,
  IdentityCardFrame,
  MirrorFrame,
  Section,
  Stack,
  Text,
} from "@untold/ui";
import { cardPreview, hero, journey, promises } from "@/copy/haunted";

export function Hero({ signedIn = false }: { signedIn?: boolean }) {
  return (
    <Section className="pt-12 sm:pt-20">
      <Container className="grid items-center gap-12 lg:grid-cols-2">
        <Stack gap="lg" className="untold-rise">
          <Eyebrow>{hero.eyebrow}</Eyebrow>
          <Heading as="h1" size="display">
            {hero.title}
          </Heading>
          <Text size="lead" tone="muted">
            {hero.lead}
          </Text>
          <div className="flex flex-wrap items-center gap-3">
            <ButtonLink href={signedIn ? "/app" : "/sign-in"} linkComponent={Link} size="lg">
              {signedIn ? hero.ctaSignedIn : hero.cta}
            </ButtonLink>
            <ButtonLink href="#journey" variant="secondary" size="lg">
              {hero.secondaryCta}
            </ButtonLink>
          </div>
        </Stack>
        <MirrorFrame className="mx-auto w-full max-w-md">
          <div className="flex min-h-[26rem] flex-col items-center justify-end gap-4 px-8 pb-12 pt-24 text-center sm:min-h-[32rem]">
            <svg
              aria-hidden="true"
              viewBox="0 0 48 48"
              className="size-14 text-accent"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.5"
            >
              <path d="M30 6a18 18 0 1 0 12 30A15 15 0 0 1 30 6Z" />
            </svg>
            <Text tone="muted" size="small" className="max-w-[16rem]">
              {hero.mirrorCaption}
            </Text>
          </div>
        </MirrorFrame>
      </Container>
    </Section>
  );
}

export function Journey() {
  return (
    <Section id="journey" aria-labelledby="journey-title" className="scroll-mt-16">
      <Container>
        <Stack gap="md" className="max-w-2xl">
          <Eyebrow>{journey.eyebrow}</Eyebrow>
          <Heading id="journey-title" size="title">
            {journey.title}
          </Heading>
          <Text tone="muted" size="lead">
            {journey.lead}
          </Text>
        </Stack>
        <ol className="mt-12 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {journey.steps.map((step, index) => (
            <li key={step.name}>
              <Card className="h-full">
                <p className="font-display text-sm text-accent-2">
                  <span className="sr-only">Step </span>
                  {String(index + 1).padStart(2, "0")}
                </p>
                <Heading as="h3" size="subheading" className="mt-2">
                  {step.name}
                </Heading>
                <Text tone="muted" size="small" className="mt-2">
                  {step.text}
                </Text>
              </Card>
            </li>
          ))}
        </ol>
      </Container>
    </Section>
  );
}

export function Promises() {
  return (
    <Section aria-labelledby="promises-title" className="bg-bg-deep/60">
      <Container>
        <Heading id="promises-title" size="title">
          {promises.title}
        </Heading>
        <ul className="mt-10 grid gap-4 md:grid-cols-3">
          {promises.items.map((item) => (
            <li key={item.title}>
              <Card tone="raised" className="h-full">
                <Heading as="h3" size="subheading">
                  {item.title}
                </Heading>
                <Text tone="muted" className="mt-2">
                  {item.text}
                </Text>
              </Card>
            </li>
          ))}
        </ul>
      </Container>
    </Section>
  );
}

export function CardPreview() {
  return (
    <Section aria-labelledby="card-title">
      <Container className="grid items-center gap-12 lg:grid-cols-2">
        <Stack gap="md">
          <Eyebrow>{cardPreview.eyebrow}</Eyebrow>
          <Heading id="card-title" size="title">
            {cardPreview.title}
          </Heading>
          <Text tone="muted" size="lead">
            {cardPreview.lead}
          </Text>
        </Stack>
        <div className="flex justify-center">
          <IdentityCardFrame label="Identity card placeholder">
            <EmptyState
              className="h-full justify-center border-0 bg-transparent"
              headingLevel="h3"
              title={cardPreview.emptyTitle}
              description={cardPreview.emptyText}
            />
          </IdentityCardFrame>
        </div>
      </Container>
    </Section>
  );
}
