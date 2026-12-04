import { Container, Heading, Section, Text } from "@untold/ui";
import type { Metadata } from "next";
import Link from "next/link";
import { CostumeShowcase } from "@/components/judge-demo/CostumeShowcase";
import { DemoFrame, DemoHeader } from "@/components/judge-demo/DemoParts";
import { PortraitImage } from "@/components/judge-demo/PortraitImage";
import { lensFor } from "@/copy/judge-demo";
import { demoCopy as flagsCopy, readDemoFlags } from "@/lib/demo";
import { demoHref, displayName, loadDemoWorld } from "@/lib/judge/demo-world";

export const metadata: Metadata = {
  title: "Avatars: the demo gallery",
  robots: { index: false, follow: true },
};
export const dynamic = "force-dynamic";

export default async function DemoAvatarsPage({
  searchParams,
}: {
  searchParams: Promise<{ path?: string | string[] }>;
}) {
  const { slug } = lensFor((await searchParams).path);
  const world = await loadDemoWorld();
  const flags = readDemoFlags();
  const withAvatar = world.people.filter((p) => p.profile.has_avatar);
  return (
    <DemoFrame path={slug}>
      <DemoHeader
        eyebrow="Public demo, read-only"
        title="Portraits in the mirror"
        lead="A portrait appears here only if its fictional owner generated one and chose to publish it. You can look at them, and nothing on these pages can make a new one."
      />
      <CostumeShowcase path={slug} />
      {world.people.length === 0 ? (
        <Section className="pt-0 sm:pt-0">
          <Container>
            <div
              role="status"
              className="max-w-2xl rounded-card border border-border bg-surface p-6"
            >
              <Heading as="h2" size="subheading">
                No portraits have been published here yet
              </Heading>
              <Text tone="muted" className="mt-2">
                The public API has no published demo portraits right now. The costume artwork above
                is pre-made and does not come from it.
              </Text>
            </div>
          </Container>
        </Section>
      ) : (
        <Section className="pt-0 sm:pt-0">
          <Container>
            <Text tone="muted" size="small">
              {withAvatar.length} of {world.people.length} fictional people have a published
              portrait. Everyone else shows a plain monogram, which does not pretend to be a
              picture.
            </Text>
            {flags.placeholderAvatars ? (
              <div
                role="note"
                className="mt-4 max-w-2xl rounded-card border border-border bg-surface p-4"
              >
                <Text size="small">{flagsCopy.placeholderAvatar}</Text>
              </div>
            ) : null}
            {withAvatar.length === 0 ? (
              <div
                role="status"
                className="mt-8 max-w-2xl rounded-card border border-border bg-surface p-6"
              >
                <Heading as="h2" size="subheading">
                  No portraits have been published here yet
                </Heading>
                <Text tone="muted" className="mt-2">
                  Portraits are made through the avatar studio, with the owner&rsquo;s approval of
                  exactly what is sent. This demo has none published, and the judge pages never
                  generate one.
                </Text>
              </div>
            ) : (
              <ul className="mt-8 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
                {withAvatar.map(({ handle, profile }) => (
                  <li key={handle}>
                    <figure className="grid justify-items-center gap-3 rounded-card border border-border bg-surface p-5 text-center">
                      <div className="size-40 overflow-hidden rounded-t-[999px] rounded-b-[2rem] border-2 border-accent/70 bg-surface-raised">
                        <PortraitImage
                          src={`/u/${handle}/avatar`}
                          alt={`Portrait chosen by ${displayName(profile)}`}
                          size={160}
                          initial={displayName(profile).replace(/^@/, "").charAt(0).toUpperCase()}
                        />
                      </div>
                      <figcaption>
                        <Link
                          href={demoHref(`people/${handle}`, slug)}
                          className="inline-flex min-h-11 items-center font-display text-lg underline-offset-4 hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
                        >
                          {displayName(profile)}
                        </Link>
                        <span className="block text-sm text-muted">@{handle}</span>
                      </figcaption>
                    </figure>
                  </li>
                ))}
              </ul>
            )}
          </Container>
        </Section>
      )}
    </DemoFrame>
  );
}
