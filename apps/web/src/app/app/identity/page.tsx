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
import { AttributeCard } from "@/components/identity/AttributeCard";
import { AuthorForm } from "@/components/identity/AuthorForm";
import { identityCopy } from "@/copy/haunted";
import { api } from "@/lib/api/client";
import { authorAction } from "./actions";

export const metadata: Metadata = { title: "Your identity" };
export const dynamic = "force-dynamic";

export default async function IdentityPage() {
  let view;
  try {
    view = await api.getIdentity();
  } catch (error) {
    return failureView(error, "/app/identity");
  }
  const promoted = view.attributes.filter((a) => a.origin === "promoted");
  const authored = view.attributes.filter((a) => a.origin === "authored");
  const sections = [
    { key: "promoted", items: promoted, copy: identityCopy.sections.promoted },
    { key: "authored", items: authored, copy: identityCopy.sections.authored },
  ] as const;
  return (
    <Section className="pt-12 sm:pt-16">
      <Container>
        <Stack gap="lg">
          <Stack gap="sm" className="max-w-2xl">
            <Eyebrow>{identityCopy.eyebrow}</Eyebrow>
            <Heading as="h1" size="title">
              {identityCopy.title}
            </Heading>
            <Text tone="muted" size="lead">
              {identityCopy.lead}
            </Text>
            <Text size="small" tone="muted">
              {identityCopy.publicNote}
            </Text>
          </Stack>
          <div className="flex flex-wrap gap-3">
            <ButtonLink href="/app/identity/versions" linkComponent={Link} variant="secondary">
              Versions and history
            </ButtonLink>
            <ButtonLink href="/app/reconcile" linkComponent={Link} variant="secondary">
              Compare your assistants
            </ButtonLink>
          </div>

          {view.attributes.length === 0 ? (
            <EmptyState title={identityCopy.empty.title} description={identityCopy.empty.text} />
          ) : null}

          {sections.map(({ key, items, copy }) =>
            items.length === 0 ? null : (
              <section key={key} aria-labelledby={`sec-${key}`}>
                <Heading as="h2" size="heading" id={`sec-${key}`}>
                  {copy.title}
                </Heading>
                <Text tone="muted" size="small" className="mt-1 max-w-2xl">
                  {copy.lead}
                </Text>
                <ul className="mt-4 grid gap-4 md:grid-cols-2">
                  {items.map((a) => (
                    <li key={a.id}>
                      <AttributeCard attribute={a} />
                    </li>
                  ))}
                </ul>
              </section>
            ),
          )}

          <section aria-labelledby="sec-write">
            <Heading as="h2" size="heading" id="sec-write">
              Write your own
            </Heading>
            <Text tone="muted" size="small" className="mb-4 mt-1 max-w-2xl">
              Say something about yourself in your own words. It starts private.
            </Text>
            <AuthorForm author={authorAction} />
          </section>

          {view.removed.length > 0 ? (
            <section aria-labelledby="sec-removed">
              <Heading as="h2" size="heading" id="sec-removed">
                Removed
              </Heading>
              <Text tone="muted" size="small" className="mt-1 max-w-2xl">
                Out of your identity and every public view. You can restore them.
              </Text>
              <ul className="mt-4 grid gap-2">
                {view.removed.map((a) => (
                  <li key={a.id}>
                    <Link
                      href={`/app/identity/${a.id}`}
                      className="inline-flex min-h-11 items-center text-accent underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
                    >
                      {a.label}
                    </Link>
                  </li>
                ))}
              </ul>
            </section>
          ) : null}
        </Stack>
      </Container>
    </Section>
  );
}
