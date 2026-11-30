import { Container, Eyebrow, Heading, Section, Stack } from "@untold/ui";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { failureView } from "@/components/ApiFailure";
import { CircleView } from "@/components/social/CircleView";
import { ApiError, api } from "@/lib/api/client";

export const metadata: Metadata = { title: "Circle" };
export const dynamic = "force-dynamic";

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

export default async function CirclePage({ params }: { params: Promise<{ circleId: string }> }) {
  const { circleId } = await params;
  if (!UUID.test(circleId)) notFound();
  let circle, state;
  try {
    [circle, state] = await Promise.all([api.getCircle(circleId), api.getPublishState()]);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) notFound();
    return failureView(error, `/app/circles/${circleId}`);
  }
  return (
    <Section className="pt-10 sm:pt-14">
      <Container>
        <Stack gap="lg">
          <nav aria-label="Breadcrumb">
            <Link
              href="/app/circles"
              className="inline-flex min-h-11 items-center text-accent underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
            >
              All Circles
            </Link>
          </nav>
          <Stack gap="sm">
            <Eyebrow>Circle</Eyebrow>
            <Heading as="h1" size="title">
              {circle.name}
            </Heading>
          </Stack>
          <CircleView circle={circle} canAct={state.published} />
        </Stack>
      </Container>
    </Section>
  );
}
