import { Container, Heading, Section, Text } from "@untold/ui";
import type { Metadata } from "next";
import Link from "next/link";
import { DemoFrame, DemoHeader } from "@/components/judge-demo/DemoParts";
import { Groups, Legend, Sources } from "@/components/judge-demo/Walkthrough";
import { judgeDemo, lensFor } from "@/copy/judge-demo";
import { demoHref } from "@/lib/judge/demo-world";

export const metadata: Metadata = {
  title: "Reconciliation: a read-only replay",
  robots: { index: false, follow: true },
};

const LEAD: Record<string, string> = {
  "impossible-idea":
    "Two assistants describe the same fictional person. Read both, then see where the mirror found agreement, variation and a flat contradiction, and what the person decided.",
  "haunted-experience":
    "The review the guest went through: confirm, edit or reject each discovery, then settle what the assistants disagree about.",
  "behind-the-mirror":
    "The same deterministic reconciliation engine the product runs, replayed over the seeded synthetic replies.",
  "simplicity-by-design":
    "Two sources, four plain kinds of result, and one decision for each. No settings, no jargon.",
};

export default async function DemoReconcilePage({
  searchParams,
}: {
  searchParams: Promise<{ path?: string | string[] }>;
}) {
  const { slug } = lensFor((await searchParams).path);
  const s = judgeDemo.summary;
  const lead =
    (slug && LEAD[slug]) ||
    "The guest's two synthetic source replies, what the guest decided about each statement, and what the reconciliation engine found.";
  return (
    <DemoFrame path={slug}>
      <DemoHeader
        eyebrow="Public demo, read-only"
        title="The reconciliation, replayed"
        lead={lead}
      />
      <Section className="pt-0 sm:pt-0">
        <Container>
          <div role="note" className="max-w-3xl rounded-card border border-border bg-surface p-4">
            <Text size="small">
              This is a replay, not a live account. The two replies are synthetic samples written
              for the demo and imported by the demo seed. The groups come from the same
              deterministic engine the product runs, and the decisions are the ones the seed records
              for the Mirror Guest. In a real account the evidence on this page is owner-only and
              never public.
            </Text>
          </div>
          <div className="mt-6">
            <Legend />
          </div>
          <ul aria-label="Result" className="mt-6 flex flex-wrap gap-2">
            {(
              [
                ["Conflicts", s.contradiction],
                ["Described differently", s.variation],
                ["Agreements", s.agreement],
                ["One source", s.unique],
                ["Decided", s.decided],
                ["Decided later", s.deferred],
              ] as const
            ).map(([label, n]) => (
              <li
                key={label}
                className="rounded-pill border border-border-strong px-4 py-1 text-sm text-text"
              >
                {n} {label.toLowerCase()}
              </li>
            ))}
          </ul>
        </Container>
      </Section>
      <Section id="sources" aria-labelledby="sources-title" className="scroll-mt-20 pt-0 sm:pt-0">
        <Container>
          <Heading as="h2" size="heading" id="sources-title">
            Two synthetic sources
          </Heading>
          <Text tone="muted" size="small" className="mb-6 mt-1">
            What each assistant said, and what the guest decided about each statement while
            reviewing.
          </Text>
          <Sources sources={judgeDemo.sources} groups={judgeDemo.groups} />
        </Container>
      </Section>
      <Section id="groups" aria-labelledby="groups-title" className="scroll-mt-20 pt-0 sm:pt-0">
        <Container>
          <Heading as="h2" size="heading" id="groups-title" className="mb-8">
            What the mirror found
          </Heading>
          <Groups groups={judgeDemo.groups} />
        </Container>
      </Section>
      <Section className="pt-0 sm:pt-0">
        <Container>
          <Text>
            See the identity these decisions produced:{" "}
            <Link
              href={demoHref(`people/${judgeDemo.judge_handle}`, slug)}
              className="inline-flex min-h-11 items-center text-accent underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
            >
              the guest&rsquo;s public page
            </Link>
            .
          </Text>
        </Container>
      </Section>
    </DemoFrame>
  );
}
