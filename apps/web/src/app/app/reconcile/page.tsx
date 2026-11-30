import {
  ButtonLink,
  Container,
  EmptyState,
  Eyebrow,
  Heading,
  Section,
  Stack,
  Text,
} from "@untold/ui";
import type { Metadata } from "next";
import Link from "next/link";
import { failureView } from "@/components/ApiFailure";
import { GroupCard } from "@/components/reconcile/GroupCard";
import { ReconcileButton } from "@/components/reconcile/ReconcileButton";
import { reconcileCopy } from "@/copy/haunted";
import { api } from "@/lib/api/client";
import type { GroupKind } from "@/lib/api/types";
import { promoteAction } from "../identity/actions";
import { decideGroupAction, reconcileAction } from "./actions";

export const metadata: Metadata = { title: "Compare your assistants" };
export const dynamic = "force-dynamic";

const ORDER: GroupKind[] = ["contradiction", "variation", "agreement", "unique"];

export default async function ReconcilePage() {
  let view, providers, identity;
  try {
    [view, providers, identity] = await Promise.all([
      api.getReconciliation(),
      api.getProviders(),
      api.getIdentity(),
    ]);
  } catch (error) {
    return failureView(error, "/app/reconcile");
  }
  const labels = Object.fromEntries(providers.map((p) => [p.id, p.label]));
  const run = view.run;
  const current = run !== null && !view.stale;
  const promotedDecisionIds = identity.attributes.flatMap((a) =>
    a.promoted_decision_id === null ? [] : [a.promoted_decision_id],
  );

  return (
    <Section className="pt-12 sm:pt-16">
      <Container>
        <Stack gap="lg">
          <Stack gap="sm" className="max-w-2xl">
            <Eyebrow>{reconcileCopy.eyebrow}</Eyebrow>
            <Heading as="h1" size="title">
              {reconcileCopy.title}
            </Heading>
            <Text tone="muted" size="lead">
              {reconcileCopy.lead}
            </Text>
            {current ? (
              <Text size="small" tone="muted">
                Comparison {run.version}: {run.observation_count} discoveries from{" "}
                {run.source_count} {run.source_count === 1 ? "reply" : "replies"}.
              </Text>
            ) : null}
          </Stack>

          {view.eligible_observations === 0 ? (
            <EmptyState
              title={reconcileCopy.empty.title}
              description={reconcileCopy.empty.text}
              action={
                <ButtonLink href="/app/summon" linkComponent={Link}>
                  Choose an assistant
                </ButtonLink>
              }
            />
          ) : null}

          {view.eligible_observations > 0 && !current ? (
            <div role="status" className="rounded-card border border-accent-2/70 p-4">
              <Heading as="h2" size="subheading">
                {view.stale ? "Your discoveries have changed" : "Ready to compare"}
              </Heading>
              <Text size="small" className="mb-4 mt-2 max-w-2xl">
                {view.stale
                  ? "Something was added, edited, rejected or deleted since the last comparison, so it is no longer shown. Your earlier decisions are kept and will apply again wherever a group has not changed."
                  : `${view.eligible_observations} discoveries from ${view.sources.length} ${view.sources.length === 1 ? "reply" : "replies"} are ready to be lined up.`}
              </Text>
              <ReconcileButton
                reconcile={reconcileAction}
                label={view.stale ? "Compare again" : "Compare what I have"}
              />
            </div>
          ) : null}

          {current && view.single_source ? (
            <div role="status" className="rounded-card border border-accent-2/70 p-4">
              <Heading as="h2" size="subheading">
                {reconcileCopy.singleSource.title}
              </Heading>
              <Text size="small" className="mb-4 mt-2 max-w-2xl">
                {reconcileCopy.singleSource.text}
              </Text>
              <ButtonLink href="/app/summon" linkComponent={Link}>
                Choose another assistant
              </ButtonLink>
            </div>
          ) : null}

          {current ? (
            <Text size="small" tone="muted" role="status">
              {view.summary.undecided} to decide, {view.summary.decided} decided,{" "}
              {view.summary.deferred} for later.
            </Text>
          ) : null}

          {current
            ? ORDER.map((kind) => {
                const items = view.groups.filter((g) => g.kind === kind);
                if (items.length === 0) return null;
                const copy = reconcileCopy.sections[kind];
                return (
                  <section key={kind} aria-labelledby={`sec-${kind}`}>
                    <Heading as="h2" size="heading" id={`sec-${kind}`}>
                      {copy.title}
                    </Heading>
                    <Text tone="muted" size="small" className="mt-1 max-w-2xl">
                      {copy.lead}
                    </Text>
                    <ul className="mt-4 grid gap-4 md:grid-cols-2">
                      {items.map((g) => (
                        <li key={g.id}>
                          <GroupCard
                            group={g}
                            runId={run.id}
                            labels={labels}
                            decide={decideGroupAction}
                            promote={promoteAction}
                            promotedDecisionIds={promotedDecisionIds}
                          />
                        </li>
                      ))}
                    </ul>
                  </section>
                );
              })
            : null}
        </Stack>
      </Container>
    </Section>
  );
}
