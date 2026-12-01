import { ButtonLink, Container, Eyebrow, Heading, Section, Stack, Text } from "@untold/ui";
import type { Metadata } from "next";
import Link from "next/link";
import { failureView } from "@/components/ApiFailure";
import { DeleteAccount } from "@/components/DeleteAccount";
import { api } from "@/lib/api/client";
import { deleteAccountAction } from "./actions";

export const metadata: Metadata = { title: "Your account" };
export const dynamic = "force-dynamic";

export default async function AccountPage() {
  try {
    await api.getMe();
  } catch (error) {
    return failureView(error, "/app/account");
  }
  return (
    <Section className="pt-12 sm:pt-16">
      <Container>
        <Stack gap="lg">
          <Stack gap="sm" className="max-w-2xl">
            <Eyebrow>Your account</Eyebrow>
            <Heading as="h1" size="title">
              Delete your account
            </Heading>
            <Text tone="muted" size="lead">
              You can leave and take everything with you.
            </Text>
          </Stack>
          <section aria-labelledby="gone-h" className="grid max-w-2xl gap-3">
            <Heading as="h2" size="heading" id="gone-h">
              What is deleted
            </Heading>
            <ul className="list-disc pl-5 text-sm">
              <li>Your sign-in account and profile.</li>
              <li>
                Pasted AI replies, discoveries, comparisons and your identity with its history.
              </li>
              <li>Cards, generated pictures and their stored files.</li>
              <li>Your public page and handle. The address stops working at once.</li>
              <li>Follows, connections, blocks, notices and the Circles you own.</li>
            </ul>
            <Heading as="h2" size="heading">
              What is kept
            </Heading>
            <Text size="small">
              Nothing that identifies you. A stored picture file is removed right away. If storage
              cannot be reached, a record of its file name (which begins with a random id, not your
              name or email) is kept only until the file is confirmed deleted.
            </Text>
          </section>
          <div className="max-w-2xl">
            <DeleteAccount remove={deleteAccountAction} />
          </div>
          <div>
            <ButtonLink href="/app" linkComponent={Link} variant="secondary">
              Back to your reflection
            </ButtonLink>
          </div>
        </Stack>
      </Container>
    </Section>
  );
}
