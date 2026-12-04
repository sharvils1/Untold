import { Container, Eyebrow, Heading, Section, Text } from "@untold/ui";
import Link from "next/link";
import type { ReactNode } from "react";
import { DemoBadge } from "@/components/DemoBadge";
import { demoCopy } from "@/copy/judge-demo";
import { findPath } from "@/copy/judges";
import type { PublicProfileBody } from "@/lib/api/types";
import { demoHref, displayName, type DemoSource, type DemoWorld } from "@/lib/judge/demo-world";
import { HALLOWEEN_LABEL, halloweenFor } from "@/lib/judge/halloween";
import { PortraitImage } from "./PortraitImage";

const link =
  "text-accent underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent";
const tap = "inline-flex min-h-11 items-center";

/**
 * The frame around every public judge-demo page: a plain statement that this is a fictional,
 * read-only world, and navigation that stays inside it. The only way out is the explicit
 * "Enter the full product" link.
 */
export function DemoFrame({ path, children }: { path: string | null; children: ReactNode }) {
  const current = path ? findPath(path) : undefined;
  const items = [
    { label: demoCopy.nav.discover, href: demoHref("discover", path) },
    { label: demoCopy.nav.reconcile, href: demoHref("reconcile", path) },
    { label: demoCopy.nav.cards, href: demoHref("cards", path) },
    { label: demoCopy.nav.avatars, href: demoHref("avatars", path) },
  ];
  return (
    <>
      <Section className="pb-0 pt-8 sm:pt-10">
        <Container>
          <div className="grid gap-4">
            <p className="text-xs font-semibold uppercase tracking-[0.2em] text-accent">
              {current ? (
                <>
                  Exploring: {current.name}
                  <span className="text-muted"> ({current.lens})</span>
                </>
              ) : (
                demoCopy.nav.noPath
              )}
            </p>
            <div role="note" className="rounded-card border border-accent-2 bg-surface p-4">
              <Text size="small">{demoCopy.banner}</Text>
            </div>
            <nav
              aria-label={demoCopy.nav.label}
              className="flex flex-wrap items-center gap-x-5 gap-y-1"
            >
              <Link href="/judges" className={`${tap} ${link}`}>
                {demoCopy.nav.paths}
              </Link>
              {current ? (
                <Link href={`/judges/${current.slug}`} className={`${tap} ${link}`}>
                  Back to {current.name}
                </Link>
              ) : (
                <Link href="/judges#paths" className={`${tap} ${link}`}>
                  {demoCopy.nav.choosePath}
                </Link>
              )}
              {items.map((i) => (
                <Link key={i.href} href={i.href} className={`${tap} ${link}`}>
                  {i.label}
                </Link>
              ))}
              <Link
                href="/sign-in"
                data-full-product=""
                className={`${tap} ml-auto text-sm text-muted underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent`}
              >
                {demoCopy.nav.enter}
              </Link>
            </nav>
          </div>
        </Container>
      </Section>
      {children}
    </>
  );
}

export function DemoHeader({
  eyebrow,
  title,
  lead,
}: {
  eyebrow: string;
  title: string;
  lead?: string;
}) {
  return (
    <Section className="pb-6 pt-6 sm:pb-8 sm:pt-10">
      <Container>
        <div className="grid max-w-3xl gap-3">
          <Eyebrow>{eyebrow}</Eyebrow>
          <Heading as="h1" size="title">
            {title}
          </Heading>
          {lead ? (
            <Text tone="muted" size="lead">
              {lead}
            </Text>
          ) : null}
        </div>
      </Container>
    </Section>
  );
}

/** An honest state for a world that is missing or unreachable. Nothing is invented. */
export function DemoWorldState({ world }: { world: DemoWorld }) {
  const copy =
    world.unavailable && world.people.length === 0 ? demoCopy.unavailable : demoCopy.notSeeded;
  return (
    <Section className="pt-4">
      <Container>
        <div role="status" className="max-w-2xl rounded-card border border-border bg-surface p-6">
          <Heading as="h2" size="subheading">
            {copy.title}
          </Heading>
          <Text tone="muted" className="mt-2">
            {copy.body}
          </Text>
        </div>
      </Container>
    </Section>
  );
}

/** Says plainly that these people are bundled sample content, not read from the live API. */
export function FixtureNotice() {
  return (
    <Section className="pb-4 pt-0 sm:pt-0">
      <Container>
        <div
          role="note"
          data-testid="fixture-notice"
          className="max-w-3xl rounded-card border border-accent-2 bg-surface p-4"
        >
          <Text size="small">{demoCopy.fixtureNotice}</Text>
        </div>
      </Container>
    </Section>
  );
}

export function Portrait({
  profile,
  size = "md",
}: {
  profile: PublicProfileBody;
  size?: "md" | "lg";
}) {
  const name = displayName(profile);
  const art = halloweenFor(profile.handle);
  const box = size === "lg" ? "size-24" : "size-14";
  return (
    <div
      className={`${box} shrink-0 overflow-hidden rounded-t-[999px] rounded-b-lg border border-accent/70 bg-surface-raised`}
    >
      {art ? (
        <PortraitImage
          src={art.image}
          alt={art.alt}
          size={size === "lg" ? 96 : 56}
          initial={name.replace(/^@/, "").charAt(0).toUpperCase()}
        />
      ) : profile.has_avatar ? (
        <PortraitImage
          src={`/u/${profile.handle}/avatar`}
          alt={`Portrait chosen by ${name}`}
          size={size === "lg" ? 96 : 56}
          initial={name.replace(/^@/, "").charAt(0).toUpperCase()}
        />
      ) : (
        <div
          aria-hidden="true"
          className="flex size-full items-center justify-center font-display text-xl text-accent"
        >
          {name.replace(/^@/, "").charAt(0).toUpperCase()}
        </div>
      )}
    </div>
  );
}

/** A demo person as a link into the judge demo, with the reasons they appear. */
export function PersonTile({
  profile,
  path,
  reasons = [],
  source = "api",
}: {
  profile: PublicProfileBody;
  path: string | null;
  reasons?: string[];
  source?: DemoSource;
}) {
  const name = displayName(profile);
  const art = halloweenFor(profile.handle);
  return (
    <li className="rounded-card border border-border bg-surface p-5">
      <div className="flex items-center gap-4">
        <Portrait profile={profile} />
        <div className="min-w-0">
          <Link
            href={demoHref(`people/${profile.handle}`, path)}
            className={`${tap} font-display text-lg text-text underline-offset-4 hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent`}
          >
            {name}
          </Link>
          <p className="truncate text-sm text-muted">@{profile.handle}</p>
          <div className="flex flex-wrap items-center gap-2">
            <DemoBadge />
            {source === "fixture" ? (
              <span
                title={demoCopy.sampleBadgeTitle}
                className="inline-flex items-center rounded-pill border border-accent-2 px-2 py-0.5 text-xs text-muted"
              >
                {demoCopy.sampleBadge}
                <span className="sr-only">: {demoCopy.sampleBadgeTitle}</span>
              </span>
            ) : null}
          </div>
          {art ? (
            <p className="mt-1 text-xs text-muted">
              {art.character}. {HALLOWEEN_LABEL}.
            </p>
          ) : null}
        </div>
      </div>
      {profile.introduction ? (
        <Text size="small" className="mt-3 font-display italic">
          &ldquo;{profile.introduction}&rdquo;
        </Text>
      ) : null}
      {profile.interests.length > 0 ? (
        <ul aria-label={`Interests of ${name}`} className="mt-3 flex flex-wrap gap-2">
          {profile.interests.map((i) => (
            <li key={i.id} className="rounded-pill border border-border-strong px-3 py-0.5 text-xs">
              {i.label}
            </li>
          ))}
        </ul>
      ) : null}
      {reasons.length > 0 ? (
        <ul aria-label={`Why ${name} appears`} className="mt-3 flex flex-wrap gap-2">
          {reasons.map((r) => (
            <li
              key={r}
              className="rounded-pill border border-accent px-3 py-1 text-sm text-accent-strong"
            >
              {r}
            </li>
          ))}
        </ul>
      ) : null}
    </li>
  );
}
