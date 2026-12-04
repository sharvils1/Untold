import { Container, Heading, Section, Text } from "@untold/ui";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { DemoFrame, FixtureNotice } from "@/components/judge-demo/DemoParts";
import { PublicProfileView } from "@/components/public/PublicProfileView";
import { demoCopy, judgeDemo, lensFor } from "@/copy/judge-demo";
import { readDemoFlags } from "@/lib/demo";
import { demoHref, displayName, isDemoHandle, loadDemoPerson } from "@/lib/judge/demo-world";
import { HALLOWEEN_LABEL, halloweenFor } from "@/lib/judge/halloween";

export const dynamic = "force-dynamic";

type Props = {
  params: Promise<{ handle: string }>;
  searchParams: Promise<{ path?: string | string[] }>;
};

export async function generateMetadata({ params }: Props): Promise<Metadata> {
  const { handle } = await params;
  const result = await loadDemoPerson(handle);
  const hidden = { robots: { index: false, follow: false } } as const;
  if (result.status !== "ok") return { title: "Demo profile", ...hidden };
  return { title: `${displayName(result.profile)}: a fictional demo profile`, ...hidden };
}

const link =
  "inline-flex min-h-11 items-center text-accent underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent";

export default async function DemoPersonPage({ params, searchParams }: Props) {
  const { handle } = await params;
  const { slug } = lensFor((await searchParams).path);
  if (!isDemoHandle(handle)) notFound();
  const result = await loadDemoPerson(handle);
  const flags = readDemoFlags();

  if (result.status !== "ok") {
    const copy = demoCopy.notInSample;
    return (
      <DemoFrame path={slug}>
        <Section>
          <Container>
            <div
              role="status"
              className="max-w-2xl rounded-card border border-border bg-surface p-6"
            >
              <Heading as="h1" size="subheading">
                {copy.title}
              </Heading>
              <Text tone="muted" className="mt-2">
                {copy.body}
              </Text>
              <Link href={demoHref("discover", slug)} className={`mt-3 ${link}`}>
                Back to the discoveries
              </Link>
              <Link href={demoHref("discover#costume-showcase", slug)} className={`ml-4 ${link}`}>
                Open the Costume Showcase
              </Link>
            </div>
          </Container>
        </Section>
      </DemoFrame>
    );
  }

  const { profile } = result;
  const fromFixture = result.source === "fixture";
  const art = halloweenFor(profile.handle);
  const isGuest = handle.toLowerCase() === judgeDemo.judge_handle;
  const keptPrivate = judgeDemo.groups.filter((g) => g.outcome === "private").length;
  const fields = Object.keys(profile).sort();
  return (
    <DemoFrame path={slug}>
      {fromFixture ? <FixtureNotice /> : null}
      {/* The demo label is always on here, whatever the deployment's flags say. */}
      <PublicProfileView
        profile={profile}
        avatarSrc={profile.has_avatar ? `/u/${profile.handle}/avatar` : undefined}
        cta={false}
        artwork={
          art
            ? {
                src: art.image,
                alt: art.alt,
                caption: `${art.character}. ${HALLOWEEN_LABEL}, not made by the live avatar pipeline.`,
              }
            : undefined
        }
        demo={{ seeded: true, placeholderAvatars: flags.placeholderAvatars }}
      />
      <Section id="payload" aria-labelledby="payload-title" className="scroll-mt-20 pt-0 sm:pt-0">
        <Container>
          <div className="mx-auto grid max-w-3xl gap-3 rounded-card border border-border bg-surface p-6">
            <Heading as="h2" size="subheading" id="payload-title">
              What this page is built from
            </Heading>
            <Text size="small" tone="muted">
              {fromFixture
                ? "This sample profile is bundled with the app and was not fetched from the live API. It has these fields: "
                : "The public API sent exactly these fields, with no credentials: "}
              {fields.join(", ")}. {profile.attributes.length} statements, {profile.cards.length}{" "}
              cards and {profile.interests.length} interests. Private statements, source evidence
              and contact details are not part of the response.
            </Text>
            {isGuest && !fromFixture ? (
              <Text size="small" tone="muted">
                In the reconciliation replay, {keptPrivate} statements the guest added to their
                identity were kept private. They are not on this page.{" "}
                <Link href={demoHref("reconcile#groups", slug)} className={link}>
                  See the replay
                </Link>
              </Text>
            ) : null}
            <Link href={demoHref("discover", slug)} className={link}>
              Back to the discoveries
            </Link>
          </div>
        </Container>
      </Section>
    </DemoFrame>
  );
}
