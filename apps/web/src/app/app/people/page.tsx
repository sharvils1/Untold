import { Container, Eyebrow, Heading, Section, Stack, Text } from "@untold/ui";
import type { Metadata } from "next";
import { failureView } from "@/components/ApiFailure";
import { NoticeList } from "@/components/social/NoticeList";
import { PeopleSection } from "@/components/social/PeopleSection";
import { socialCopy as copy } from "@/copy/social";
import { api } from "@/lib/api/client";
import type { PeopleKind } from "@/lib/api/types";

export const metadata: Metadata = { title: "People" };
export const dynamic = "force-dynamic";

const ORDER: PeopleKind[] = [
  "requests_in",
  "requests_out",
  "connections",
  "following",
  "followers",
  "blocked",
];

export default async function PeoplePage() {
  let notices, lists;
  try {
    [notices, lists] = await Promise.all([
      api.notifications(),
      Promise.all(ORDER.map((k) => api.people(k))),
    ]);
  } catch (error) {
    return failureView(error, "/app/people");
  }
  return (
    <Section className="pt-10 sm:pt-14">
      <Container>
        <Stack gap="lg">
          <Stack gap="sm">
            <Eyebrow>{copy.people.eyebrow}</Eyebrow>
            <Heading as="h1" size="title">
              {copy.people.title}
            </Heading>
            <Text tone="muted" className="max-w-2xl">
              {copy.people.lead}
            </Text>
          </Stack>
          <NoticeList notices={notices} />
          {ORDER.map((kind, i) => (
            <PeopleSection key={kind} kind={kind} items={lists[i] ?? []} />
          ))}
        </Stack>
      </Container>
    </Section>
  );
}
