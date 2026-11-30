import { Container, Eyebrow, Heading, Section, Stack, Text } from "@untold/ui";
import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { failureView } from "@/components/ApiFailure";
import { PublishStudio } from "@/components/publish/PublishStudio";
import { publishCopy } from "@/copy/public";
import { api } from "@/lib/api/client";
import { previewAction, publishAction, setHandleAction, unpublishAction } from "./actions";

export const metadata: Metadata = { title: "Publish" };
export const dynamic = "force-dynamic";

export default async function PublishPage() {
  let state;
  try {
    const me = await api.getMe();
    if (!me.onboarded_at) redirect("/app/onboarding");
    state = await api.getPublishState();
  } catch (error) {
    return failureView(error, "/app/publish");
  }
  return (
    <Section className="pt-10 sm:pt-14">
      <Container>
        <Stack gap="lg">
          <Stack gap="sm">
            <Eyebrow>{publishCopy.eyebrow}</Eyebrow>
            <Heading as="h1" size="title">
              {publishCopy.title}
            </Heading>
            <Text tone="muted" className="max-w-2xl">
              {publishCopy.lead}
            </Text>
          </Stack>
          <PublishStudio
            state={state}
            actions={{
              setHandle: setHandleAction,
              preview: previewAction,
              publish: publishAction,
              unpublish: unpublishAction,
            }}
          />
        </Stack>
      </Container>
    </Section>
  );
}
