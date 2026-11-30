import { Container, ErrorState, Section } from "@untold/ui";
import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { cache } from "react";
import { PublicProfileView } from "@/components/public/PublicProfileView";
import { publicCopy } from "@/copy/public";
import { getPublicProfile } from "@/lib/api/public";

export const dynamic = "force-dynamic";

const load = cache(getPublicProfile);

/** Titles and descriptions come only from the public body, never from anything private. */
export async function generateMetadata({
  params,
}: {
  params: Promise<{ handle: string }>;
}): Promise<Metadata> {
  const { handle } = await params;
  const result = await load(handle);
  const hidden = { robots: { index: false, follow: false } } as const;
  if (result.status !== "ok") return { title: publicCopy.notFound.title, ...hidden };
  const p = result.profile;
  const title = p.display_name ? `${p.display_name} (@${p.handle})` : `@${p.handle}`;
  const description = p.introduction ?? publicCopy.description(p.handle ?? handle);
  return {
    title,
    description,
    ...hidden,
    openGraph: { title, description, type: "profile", siteName: "UNTOLD" },
    twitter: { card: "summary", title, description },
  };
}

export default async function PublicProfilePage({
  params,
}: {
  params: Promise<{ handle: string }>;
}) {
  const { handle } = await params;
  const result = await load(handle);
  if (result.status === "not_found") notFound();
  if (result.status === "unavailable") {
    return (
      <Section className="pt-16">
        <Container>
          <ErrorState
            title={publicCopy.unavailable.title}
            description={publicCopy.unavailable.body}
          />
        </Container>
      </Section>
    );
  }
  const { profile } = result;
  return (
    <PublicProfileView
      profile={profile}
      avatarSrc={profile.has_avatar ? `/u/${profile.handle}/avatar` : undefined}
    />
  );
}
