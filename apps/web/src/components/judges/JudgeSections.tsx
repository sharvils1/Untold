import {
  ButtonLink,
  Card,
  Container,
  Eyebrow,
  Heading,
  MirrorFrame,
  Section,
  Stack,
  Text,
} from "@untold/ui";
import Link from "next/link";
import { PortraitImage } from "@/components/judge-demo/PortraitImage";
import { HALLOWEEN_CHARACTERS, HALLOWEEN_LABEL } from "@/lib/judge/halloween";
import {
  judgeIntro,
  judgePaths,
  stepHref,
  type Capability,
  type JudgePath,
  type JudgeStep,
} from "@/copy/judges";

export function enterHref(signedIn: boolean): string {
  return signedIn ? "/app" : "/sign-in";
}

export function JudgeHero({ signedIn }: { signedIn: boolean }) {
  return (
    <Section className="pt-12 sm:pt-20">
      <Container className="grid items-center gap-12 lg:grid-cols-[1.2fr_1fr]">
        <Stack gap="lg" className="untold-rise">
          <Eyebrow>{judgeIntro.eyebrow}</Eyebrow>
          <Heading as="h1" size="display">
            {judgeIntro.title}
          </Heading>
          <Text size="lead">{judgeIntro.sentence}</Text>
          <Text tone="muted" size="lead">
            {judgeIntro.idea}
          </Text>
          <div className="flex flex-wrap items-center gap-3">
            <ButtonLink
              href={enterHref(signedIn)}
              linkComponent={Link}
              size="lg"
              data-full-product=""
            >
              {signedIn ? judgeIntro.enterSignedIn : judgeIntro.enter}
            </ButtonLink>
            <ButtonLink href="#paths" variant="secondary" size="lg">
              {judgeIntro.choose}
            </ButtonLink>
          </div>
          <Link
            href="/judges/demo/discover#costume-showcase"
            className="inline-flex min-h-11 w-fit items-center text-accent underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
          >
            Or meet the six Halloween costumes
          </Link>
        </Stack>
        <MirrorFrame className="mx-auto w-full max-w-sm">
          <div className="flex min-h-[22rem] flex-col items-center justify-end gap-4 px-8 pb-12 pt-24 text-center">
            <svg
              aria-hidden="true"
              viewBox="0 0 48 48"
              className="size-12 text-accent"
              fill="none"
              stroke="currentColor"
              strokeWidth="1.5"
            >
              <path d="M30 6a18 18 0 1 0 12 30A15 15 0 0 1 30 6Z" />
            </svg>
            <Text tone="muted" size="small" className="max-w-[16rem]">
              {judgeIntro.guestNote}
            </Text>
          </div>
        </MirrorFrame>
      </Container>
    </Section>
  );
}

/** A doorway from the landing page to the Halloween Costume Showcase in the public demo. */
export function CostumeTeaser() {
  return (
    <Section aria-labelledby="costume-teaser-title" className="py-8 sm:py-12">
      <Container>
        <div className="grid items-center gap-6 rounded-card border border-accent/60 bg-linear-to-r from-surface-raised to-bg-deep p-6 sm:p-8 lg:grid-cols-[1.2fr_1fr]">
          <Stack gap="sm">
            <Eyebrow>Haunted Mirror costume contest</Eyebrow>
            <Heading as="h2" size="heading" id="costume-teaser-title">
              Meet six costumes from the mirror
            </Heading>
            <Text tone="muted">
              Every person has an identity of their own, and an identity can wear a costume. Open
              the showcase, then step into a fictional profile. No account needed.
            </Text>
            <div>
              <ButtonLink
                href="/judges/demo/discover#costume-showcase"
                linkComponent={Link}
                variant="secondary"
              >
                Open the Costume Showcase
              </ButtonLink>
            </div>
            <Text tone="muted" size="small">
              {HALLOWEEN_LABEL}. Fictional characters, not the judges.
            </Text>
          </Stack>
          <ul aria-label="The six costume characters" className="grid grid-cols-3 gap-3">
            {HALLOWEEN_CHARACTERS.map((x) => (
              <li key={x.key}>
                <div className="aspect-square overflow-hidden rounded-t-[999px] rounded-b-xl border border-accent/70 bg-surface-raised">
                  <PortraitImage
                    src={x.image}
                    alt={`${x.character} costume`}
                    size={160}
                    initial={x.person.charAt(0).toUpperCase()}
                  />
                </div>
                <p className="mt-1 text-center text-xs text-muted">{x.character}</p>
              </li>
            ))}
          </ul>
        </div>
      </Container>
    </Section>
  );
}

export function PathGrid() {
  return (
    <Section id="paths" aria-labelledby="paths-title" className="scroll-mt-16">
      <Container>
        <Stack gap="md" className="max-w-2xl">
          <Eyebrow>Six ways in</Eyebrow>
          <Heading id="paths-title" size="title">
            Choose how to walk through.
          </Heading>
          <Text tone="muted" size="lead">
            One product, six doors. Each path uses the real screens and takes a few minutes.
          </Text>
        </Stack>
        <ol className="mt-12 grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {judgePaths.map((path, index) => (
            <li key={path.slug}>
              <Link
                href={`/judges/${path.slug}`}
                className="group block h-full rounded-card focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-accent"
              >
                <Card className="h-full transition-colors group-hover:border-accent">
                  <p className="font-display text-sm text-accent-2">
                    <span className="sr-only">Path </span>
                    {String(index + 1).padStart(2, "0")}
                  </p>
                  <Heading as="h3" size="subheading" className="mt-2">
                    {path.name}
                  </Heading>
                  <p className="mt-1 text-xs font-semibold uppercase tracking-[0.2em] text-accent">
                    {path.lens}
                  </p>
                  <Text tone="muted" size="small" className="mt-3">
                    {path.tagline}
                  </Text>
                  <span className="mt-4 inline-block text-sm text-accent underline underline-offset-4">
                    Begin this path
                    <span className="sr-only">: {path.name}</span>
                  </span>
                </Card>
              </Link>
            </li>
          ))}
        </ol>
      </Container>
    </Section>
  );
}

export function HonestStrip() {
  return (
    <Section aria-labelledby="honest-title" className="bg-bg-deep/60">
      <Container>
        <Heading id="honest-title" size="title">
          {judgeIntro.honestTitle}
        </Heading>
        <ul className="mt-10 grid gap-4 md:grid-cols-3">
          {judgeIntro.honest.map((item) => (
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

export function StepList({ steps, pathSlug }: { steps: readonly JudgeStep[]; pathSlug: string }) {
  return (
    <ol className="grid gap-4 md:grid-cols-2">
      {steps.map((step, index) => {
        const href = stepHref(step, pathSlug);
        const external = step.kind === "repo";
        return (
          <li key={step.title}>
            <Card className="h-full">
              <p className="font-display text-sm text-accent-2">
                <span className="sr-only">Step </span>
                {String(index + 1).padStart(2, "0")}
              </p>
              <Heading as="h3" size="subheading" className="mt-2">
                {step.title}
              </Heading>
              <Text tone="muted" size="small" className="mt-2">
                {step.text}
              </Text>
              <p className="mt-3 text-xs text-muted">
                {step.kind === "repo" ? "Opens the repository" : "Public demo, read-only"}
              </p>
              {external ? (
                <a
                  href={href}
                  target="_blank"
                  rel="noreferrer"
                  className="mt-2 inline-flex min-h-11 items-center text-accent underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
                >
                  {step.cta}
                  <span className="sr-only"> (opens in a new tab)</span>
                </a>
              ) : (
                <Link
                  href={href}
                  className="mt-2 inline-flex min-h-11 items-center text-accent underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
                >
                  {step.cta}
                </Link>
              )}
            </Card>
          </li>
        );
      })}
    </ol>
  );
}

export function CapabilityTable({ title, items }: { title: string; items: readonly Capability[] }) {
  return (
    <Section aria-labelledby="capabilities-title" className="bg-bg-deep/60">
      <Container>
        <Heading id="capabilities-title" size="heading">
          {title}
        </Heading>
        <ul className="mt-8 grid gap-3">
          {items.map((c) => (
            <li
              key={c.name}
              className="flex flex-col gap-1 rounded-card border border-border bg-surface p-4 sm:flex-row sm:items-baseline sm:gap-6"
            >
              <span className="font-display text-lg sm:w-64 sm:shrink-0">{c.name}</span>
              <span className="w-fit rounded-pill border border-border-strong px-3 py-0.5 text-sm text-accent-strong">
                {c.status}
              </span>
              <span className="text-sm text-muted">{c.note}</span>
            </li>
          ))}
        </ul>
      </Container>
    </Section>
  );
}

export function PathBody({ path, signedIn }: { path: JudgePath; signedIn: boolean }) {
  const index = judgePaths.findIndex((p) => p.slug === path.slug);
  const next = judgePaths[(index + 1) % judgePaths.length]!;
  const apiBase = process.env.NEXT_PUBLIC_API_BASE_URL;
  return (
    <>
      <Section className="pt-12 sm:pt-16">
        <Container>
          <Stack gap="lg">
            <Link
              href="/judges"
              className="inline-flex min-h-11 w-fit items-center text-sm text-accent underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
            >
              All six paths
            </Link>
            <Stack gap="sm" className="max-w-3xl">
              <Eyebrow>{path.lens}</Eyebrow>
              <Heading as="h1" size="display">
                {path.name}
              </Heading>
              <Text size="lead" tone="muted" className="mt-3">
                {path.pitch}
              </Text>
            </Stack>
            <Card tone="raised" className="max-w-3xl">
              <Text size="small">
                No account needed. Every step below opens a public, read-only demo made from a
                fictional community, and nothing in it can be changed. When you want to try UNTOLD
                with your own identity, enter the full product at the end.
              </Text>
            </Card>
          </Stack>
        </Container>
      </Section>
      <Section className="pt-0 sm:pt-0" aria-labelledby="steps-title">
        <Container>
          <Heading id="steps-title" size="heading" className="mb-8">
            Walk it in this order
          </Heading>
          <StepList steps={path.steps} pathSlug={path.slug} />
        </Container>
      </Section>
      <Section className="pt-0 sm:pt-0" aria-labelledby="notice-title">
        <Container>
          <Heading id="notice-title" size="heading">
            What to look for
          </Heading>
          <ul className="mt-6 grid gap-3 md:grid-cols-3">
            {path.notice.map((n) => (
              <li key={n}>
                <Card tone="raised" className="h-full">
                  <Text size="small">{n}</Text>
                </Card>
              </li>
            ))}
          </ul>
          {path.slug === "under-the-hood" && apiBase ? (
            <p className="mt-6 text-sm text-muted">
              Live check:{" "}
              <a
                href={`${apiBase.replace(/\/$/, "")}/api/health`}
                target="_blank"
                rel="noreferrer"
                className="text-accent underline underline-offset-4"
              >
                the API health endpoint
              </a>
              .
            </p>
          ) : null}
        </Container>
      </Section>
      {path.capabilities && path.capabilitiesTitle ? (
        <CapabilityTable title={path.capabilitiesTitle} items={path.capabilities} />
      ) : null}
      <Section>
        <Container className="flex flex-wrap items-center justify-between gap-4">
          <ButtonLink href={enterHref(signedIn)} linkComponent={Link} data-full-product="">
            {signedIn ? judgeIntro.enterSignedIn : judgeIntro.enter}
          </ButtonLink>
          <Link
            href={`/judges/${next.slug}`}
            className="inline-flex min-h-11 items-center text-accent underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
          >
            Next path: {next.name}
          </Link>
        </Container>
      </Section>
    </>
  );
}
