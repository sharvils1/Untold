import { ButtonLink, Container, Eyebrow, Heading, Section, Stack, Text } from "@untold/ui";
import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { failureView } from "@/components/ApiFailure";
import { VisibilityBadge, badge } from "@/components/identity/AttributeCard";
import { AttributeEditor } from "@/components/identity/AttributeEditor";
import { identityCopy } from "@/copy/haunted";
import { ApiError, api } from "@/lib/api/client";
import { basisHelp, confidenceLabel, identityBasisLabel, kindLabel } from "@/lib/extraction/format";
import { removeAction, restoreAction, updateAction } from "../actions";

export const metadata: Metadata = { title: "Inspect" };
export const dynamic = "force-dynamic";

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const ACTIONS: Record<string, string> = {
  promote: "Added from a comparison",
  author: "Written by you",
  edit: "Wording changed",
  visibility: "Visibility changed",
  remove: "Removed",
  restore: "Restored",
};

function when(iso: string) {
  return new Date(iso).toISOString().slice(0, 16).replace("T", " ") + " UTC";
}

export default async function AttributePage({
  params,
}: {
  params: Promise<{ attributeId: string }>;
}) {
  const { attributeId } = await params;
  if (!UUID.test(attributeId)) notFound();
  const path = `/app/identity/${attributeId}`;
  let detail, providers;
  try {
    [detail, providers] = await Promise.all([
      api.getIdentityAttribute(attributeId),
      api.getProviders(),
    ]);
  } catch (error) {
    if (error instanceof ApiError && error.status === 404) notFound();
    return failureView(error, path);
  }
  const { attribute: a, sources, history } = detail;
  const names = Object.fromEntries(providers.map((p) => [p.id, p.label]));
  return (
    <Section className="pt-12 sm:pt-16">
      <Container>
        <Stack gap="lg">
          <Stack gap="sm" className="max-w-2xl">
            <Eyebrow>Inspect</Eyebrow>
            <Heading as="h1" size="title">
              {a.label}
            </Heading>
            <Text size="lead">{a.value}</Text>
            <div className="flex flex-wrap gap-2">
              <VisibilityBadge visibility={a.visibility} />
              <span className={`${badge} border-accent text-accent-strong`}>
                {identityBasisLabel(a.basis)}
              </span>
              <span className={`${badge} border-border-strong text-muted`}>
                {a.status === "removed"
                  ? "Removed"
                  : a.status === "edited"
                    ? "Edited by you"
                    : "Confirmed by you"}
              </span>
            </div>
            <Text size="small" tone="muted">
              {a.basis === "user_stated"
                ? "You wrote this yourself, so it has no assistant confidence."
                : `${basisHelp[a.basis as "explicit" | "mixed" | "inferred"]} ${
                    a.confidence !== null ? `${confidenceLabel(a.confidence)} confidence.` : ""
                  }`}
            </Text>
            {a.status === "edited" ? (
              <Text size="small" tone="muted">
                Originally: {a.original_label}: {a.original_value}
              </Text>
            ) : null}
          </Stack>

          <section aria-labelledby="sources-h">
            <Heading as="h2" size="heading" id="sources-h">
              Where this came from
            </Heading>
            <Text tone="muted" size="small" className="mt-1 max-w-2xl">
              {identityCopy.support[a.support]}.
              {a.support === "source_rejected" || a.support === "source_deleted"
                ? ` ${identityCopy.supportHelp[a.support]}`
                : ""}
            </Text>
            {sources.length === 0 ? (
              <Text size="small" className="mt-3">
                No assistant is behind this. It is your own statement.
              </Text>
            ) : (
              <ul className="mt-4 grid gap-3 md:grid-cols-2">
                {sources.map((s, i) => (
                  <li key={i} className="rounded-card border border-border p-3">
                    {s.state === "deleted" ? (
                      <Text size="small" tone="muted">
                        A source was deleted. Its evidence is gone.
                      </Text>
                    ) : (
                      <>
                        <span className="text-xs font-semibold uppercase tracking-wide text-accent">
                          {names[s.provider ?? ""] ?? s.provider}
                          {s.role === "chosen" ? " , the wording you chose" : ""}
                        </span>
                        {s.state === "rejected" ? (
                          <span className={`${badge} ml-2 border-accent-2 text-accent-2`}>
                            You rejected this source
                          </span>
                        ) : null}
                        <p className="mt-1 text-text">
                          <strong>{s.label}: </strong>
                          {s.value}
                        </p>
                        <ul className="mt-2 grid gap-2">
                          {s.evidence.map((e, j) => (
                            <li key={j} className="rounded-card border border-border p-2 text-sm">
                              <span className="text-xs font-semibold uppercase tracking-wide text-accent">
                                {kindLabel[e.kind]}
                              </span>
                              <p className="mt-1">{e.text}</p>
                            </li>
                          ))}
                        </ul>
                      </>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </section>

          <AttributeEditor
            attribute={a}
            update={updateAction}
            remove={removeAction}
            restore={restoreAction}
          />

          <section aria-labelledby="history-h">
            <Heading as="h2" size="heading" id="history-h">
              History
            </Heading>
            <ol className="mt-4 grid gap-3">
              {history.map((h, i) => (
                <li key={i} className="rounded-card border border-border p-3 text-sm">
                  <span className="font-semibold">{ACTIONS[h.action] ?? h.action}</span>{" "}
                  <span className="text-muted">
                    version {h.revision}, {when(h.created_at)}
                  </span>
                  {h.before && h.before.value !== h.after.value ? (
                    <p className="mt-1 text-muted">
                      Before: {String(h.before.label)}: {String(h.before.value)}
                    </p>
                  ) : null}
                  <p className="mt-1">
                    {String(h.after.label)}: {String(h.after.value)}
                  </p>
                </li>
              ))}
            </ol>
          </section>

          <div>
            <ButtonLink href="/app/identity" linkComponent={Link} variant="secondary">
              Back to your identity
            </ButtonLink>
          </div>
        </Stack>
      </Container>
    </Section>
  );
}
