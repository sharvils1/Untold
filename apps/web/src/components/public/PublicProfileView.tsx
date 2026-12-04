import { Container, Eyebrow, Heading, Section, Stack, Text } from "@untold/ui";
import Link from "next/link";
import { CardView } from "@/components/studio/CardView";
import { DemoBadge } from "@/components/DemoBadge";
import { PortraitImage } from "@/components/judge-demo/PortraitImage";
import { publicCopy } from "@/copy/public";
import type { PublicProfileBody } from "@/lib/api/types";
import { toRenderable } from "@/lib/public/card";
import { demoCopy, isDemoPerson, readDemoFlags, type DemoFlags } from "@/lib/demo";

const CATEGORY: Record<string, string> = {
  interest: "Interests",
  value: "Values",
  strength: "Strengths",
  communication_style: "How they communicate",
  creative_expression: "Creative expression",
  goal: "Goals",
  personality_trait: "Personality",
  archetype: "Archetypes",
  custom: "In their words",
};
const ORDER = Object.keys(CATEGORY);

const since = (iso: string | null | undefined) =>
  iso
    ? new Date(iso).toLocaleDateString("en-GB", { month: "long", year: "numeric", timeZone: "UTC" })
    : null;

/** A person's own words, on a page of their own. Presentational: it renders only what the API sent. */
export function PublicProfileView({
  profile,
  avatarSrc,
  preview = false,
  cta,
  demo = readDemoFlags(),
  artwork,
}: {
  profile: PublicProfileBody;
  avatarSrc?: string;
  /** Rendered inside the owner's publish flow: no avatar request, no sign-up call to action. */
  preview?: boolean;
  /** Show the sign-up call to action. Defaults to on, except inside the publish preview. */
  cta?: boolean;
  /** Demo labels; read from the environment unless a test passes them. */
  demo?: DemoFlags;
  /** Judge demo only: pre-made artwork for a fictional person, with its label. */
  artwork?: { src: string; alt: string; caption: string };
}) {
  const demoPerson = isDemoPerson(profile.handle ?? "", demo);
  const name = profile.display_name ?? `@${profile.handle}`;
  const groups = ORDER.map((key) => ({
    key,
    label: CATEGORY[key],
    items: profile.attributes.filter((a) => a.category === key),
  })).filter((g) => g.items.length > 0);
  const started = since(profile.published_at);
  const showAvatar = profile.has_avatar && avatarSrc;

  return (
    <article aria-labelledby="profile-name">
      <Section className="pt-10 sm:pt-16">
        <Container>
          <div className="mx-auto grid max-w-3xl justify-items-center gap-6 text-center">
            <div className="relative">
              <div
                aria-hidden="true"
                className="absolute -inset-6 -z-10 rounded-full bg-purple/40 blur-3xl"
              />
              <div className="size-44 overflow-hidden rounded-t-[999px] rounded-b-[2rem] border-2 border-accent/70 bg-linear-to-b from-surface-raised to-bg-deep shadow-[0_0_0_6px_var(--bg),0_0_0_7px_var(--border-strong),0_30px_80px_-20px_var(--purple)] sm:size-56">
                {artwork ? (
                  <PortraitImage
                    src={artwork.src}
                    alt={artwork.alt}
                    size={224}
                    initial={name.replace(/^@/, "").charAt(0).toUpperCase()}
                  />
                ) : showAvatar ? (
                  // eslint-disable-next-line @next/next/no-img-element
                  <img
                    src={avatarSrc}
                    alt={`Portrait chosen by ${name}`}
                    width={224}
                    height={224}
                    className="size-full object-cover"
                  />
                ) : (
                  <div
                    aria-hidden="true"
                    className="flex size-full items-center justify-center font-display text-6xl text-accent"
                  >
                    {name.replace(/^@/, "").charAt(0).toUpperCase()}
                  </div>
                )}
              </div>
            </div>
            {artwork ? (
              <Text tone="muted" size="small" data-testid="artwork-caption">
                {artwork.caption}
              </Text>
            ) : null}
            {!artwork && showAvatar && demo.placeholderAvatars ? (
              <Text tone="muted" size="small">
                {demoCopy.placeholderAvatar}
              </Text>
            ) : null}
            <Stack gap="sm" className="items-center">
              <Eyebrow>{publicCopy.eyebrow}</Eyebrow>
              <Heading as={preview ? "h3" : "h1"} size="title" id="profile-name">
                {name}
              </Heading>
              {profile.display_name ? (
                <Text tone="muted" size="small">
                  @{profile.handle}
                </Text>
              ) : null}
              {profile.introduction ? (
                <Text size="lead" className="max-w-2xl font-display italic">
                  &ldquo;{profile.introduction}&rdquo;
                </Text>
              ) : null}
              {started ? (
                <Text tone="muted" size="small">
                  {publicCopy.since(started)}
                </Text>
              ) : null}
              {demoPerson ? (
                <div role="note" className="grid max-w-xl justify-items-center gap-2">
                  <DemoBadge />
                  <Text tone="muted" size="small">
                    {demoCopy.profileNote}
                  </Text>
                </div>
              ) : null}
            </Stack>
            {profile.interests.length > 0 ? (
              <ul aria-label={publicCopy.interests} className="flex flex-wrap justify-center gap-2">
                {profile.interests.map((i) => (
                  <li
                    key={i.id}
                    className="rounded-pill border border-border-strong bg-surface px-3 py-1 text-sm text-text"
                  >
                    {i.label}
                  </li>
                ))}
              </ul>
            ) : null}
          </div>
        </Container>
      </Section>

      {groups.length > 0 ? (
        <Section>
          <Container>
            <div className="mx-auto grid max-w-5xl gap-10">
              <Heading as={preview ? "h4" : "h2"} size="heading">
                {publicCopy.attributes}
              </Heading>
              <div className="grid gap-8 md:grid-cols-2">
                {groups.map((g) => (
                  <section key={g.key} aria-labelledby={`group-${g.key}`}>
                    <Heading
                      as={preview ? "h4" : "h3"}
                      size="subheading"
                      id={`group-${g.key}`}
                      className="text-accent"
                    >
                      {g.label}
                    </Heading>
                    <ul className="mt-3 grid gap-3">
                      {g.items.map((a) => (
                        <li key={a.id} className="rounded-card border border-border bg-surface p-4">
                          <p className="font-display text-lg text-text">{a.label}</p>
                          <p className="mt-1 text-muted">{a.value}</p>
                        </li>
                      ))}
                    </ul>
                  </section>
                ))}
              </div>
            </div>
          </Container>
        </Section>
      ) : null}

      {profile.cards.length > 0 ? (
        <Section>
          <Container>
            <div className="mx-auto grid max-w-5xl gap-8">
              <Heading as={preview ? "h4" : "h2"} size="heading">
                {publicCopy.cards}
              </Heading>
              <ul className="grid gap-8 sm:grid-cols-2 lg:grid-cols-3">
                {profile.cards.map((card) => (
                  <li key={card.id}>
                    <figure className="rounded-card shadow-[0_30px_80px_-30px_var(--purple)]">
                      <CardView content={toRenderable(card)} audience="public" />
                    </figure>
                  </li>
                ))}
              </ul>
            </div>
          </Container>
        </Section>
      ) : null}

      {(cta ?? !preview) ? (
        <Section>
          <Container>
            <div className="mx-auto max-w-3xl rounded-card border border-border bg-surface-raised p-6 text-center">
              <Heading as={preview ? "h4" : "h2"} size="subheading">
                {publicCopy.cta.title}
              </Heading>
              <Text tone="muted" size="small" className="mt-2">
                {publicCopy.cta.body}
              </Text>
              <Link
                href="/sign-up"
                className="mt-4 inline-flex min-h-11 items-center rounded-pill bg-accent px-6 font-medium text-on-accent focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent-strong"
              >
                {publicCopy.cta.action}
              </Link>
            </div>
          </Container>
        </Section>
      ) : null}
    </article>
  );
}
