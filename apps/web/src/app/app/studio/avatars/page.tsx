import { Container, Eyebrow, Heading, Section, Stack, Text } from "@untold/ui";
import type { Metadata } from "next";
import Link from "next/link";
import { failureView } from "@/components/ApiFailure";
import { AvatarStudio } from "@/components/studio/AvatarStudio";
import { aiCopy } from "@/copy/ai";
import { api } from "@/lib/api/client";
import { demoCopy, readDemoFlags } from "@/lib/demo";
import type { AiStatus } from "@/lib/api/types";
import {
  deleteAvatarAction,
  pollAvatarAction,
  previewAvatarAction,
  selectAvatarAction,
  startAvatarAction,
} from "../ai-actions";

export const metadata: Metadata = { title: "Avatars" };
export const dynamic = "force-dynamic";

export default async function AvatarsPage() {
  let list;
  try {
    list = await api.listAvatars();
  } catch (error) {
    return failureView(error, "/app/studio/avatars");
  }
  // The pictures stay reachable even when the AI status cannot be read.
  let status: AiStatus | null = null;
  try {
    status = await api.getAiStatus();
  } catch {
    status = null;
  }
  const copy = aiCopy.avatars;

  return (
    <Section className="pt-12 sm:pt-16">
      <Container>
        <Stack gap="lg">
          <nav aria-label="Breadcrumb">
            <Link
              href="/app/studio"
              className="inline-flex min-h-11 items-center text-accent underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
            >
              {copy.back}
            </Link>
          </nav>
          <Stack gap="sm" className="max-w-2xl">
            <Eyebrow>{copy.eyebrow}</Eyebrow>
            <Heading as="h1" size="title">
              {copy.title}
            </Heading>
            <Text tone="muted" size="lead">
              {copy.lead}
            </Text>
          </Stack>
          {readDemoFlags().placeholderAvatars ? (
            <p role="note" className="max-w-2xl text-sm text-muted">
              {demoCopy.placeholderStudio}
            </p>
          ) : null}
          <AvatarStudio
            initial={list}
            available={status?.image.available ?? false}
            actions={{
              preview: previewAvatarAction,
              start: startAvatarAction,
              poll: pollAvatarAction,
              select: selectAvatarAction,
              remove: deleteAvatarAction,
            }}
          />
        </Stack>
      </Container>
    </Section>
  );
}
