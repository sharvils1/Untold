import { ButtonLink, Container, Eyebrow, Heading, Section, Stack, Text } from "@untold/ui";
import type { Metadata } from "next";
import Link from "next/link";
import { failureView } from "@/components/ApiFailure";
import { SaveVersion } from "@/components/identity/SaveVersion";
import { api } from "@/lib/api/client";
import { saveSnapshotAction } from "../actions";

export const metadata: Metadata = { title: "Identity versions" };
export const dynamic = "force-dynamic";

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

export default async function VersionsPage() {
  let identity, snapshots, revisions;
  try {
    [identity, snapshots, revisions] = await Promise.all([
      api.getIdentity(),
      api.getSnapshots(),
      api.getRevisions(),
    ]);
  } catch (error) {
    return failureView(error, "/app/identity/versions");
  }
  const label = new Map([...identity.attributes, ...identity.removed].map((a) => [a.id, a.label]));
  return (
    <Section className="pt-12 sm:pt-16">
      <Container>
        <Stack gap="lg">
          <Stack gap="sm" className="max-w-2xl">
            <Eyebrow>Your identity</Eyebrow>
            <Heading as="h1" size="title">
              Versions and history
            </Heading>
            <Text tone="muted" size="lead">
              A saved version is a frozen copy of your statements. It never changes, and it never
              includes evidence or sources.
            </Text>
          </Stack>

          <section aria-labelledby="save-h" className="grid gap-3">
            <Heading as="h2" size="heading" id="save-h">
              Save a version
            </Heading>
            <Text size="small" tone="muted">
              Change {identity.revision} of your identity.
            </Text>
            {identity.attributes.length === 0 ? (
              <Text size="small">There is nothing in your identity to save yet.</Text>
            ) : (
              <SaveVersion revision={identity.revision} save={saveSnapshotAction} />
            )}
          </section>

          <section aria-labelledby="versions-h">
            <Heading as="h2" size="heading" id="versions-h">
              Saved versions
            </Heading>
            {snapshots.length === 0 ? (
              <Text size="small" tone="muted" className="mt-2">
                No versions saved yet.
              </Text>
            ) : (
              <ul className="mt-4 grid gap-2">
                {snapshots.map((s) => (
                  <li key={s.id}>
                    <Link
                      href={`/app/identity/versions/${s.id}`}
                      className="inline-flex min-h-11 items-center text-accent underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
                    >
                      Version {s.version}
                    </Link>{" "}
                    <span className="text-sm text-muted">
                      {s.attribute_count} {s.attribute_count === 1 ? "statement" : "statements"},{" "}
                      {when(s.created_at)}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </section>

          <section aria-labelledby="history-h">
            <Heading as="h2" size="heading" id="history-h">
              Everything that changed
            </Heading>
            {revisions.length === 0 ? (
              <Text size="small" tone="muted" className="mt-2">
                Nothing has changed yet.
              </Text>
            ) : (
              <ol className="mt-4 grid gap-3">
                {revisions.map((r) => (
                  <li key={r.revision} className="rounded-card border border-border p-3 text-sm">
                    <span className="font-semibold">
                      Change {r.revision}: {ACTIONS[r.action] ?? r.action}
                    </span>{" "}
                    <span className="text-muted">{when(r.created_at)}</span>
                    <ul className="mt-1">
                      {r.changes.map((c, i) => (
                        <li key={i}>{label.get(c.attribute_id) ?? String(c.after.label)}</li>
                      ))}
                    </ul>
                  </li>
                ))}
              </ol>
            )}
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
