import { ButtonLink, Container, EmptyState, Section } from "@untold/ui";
import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = { title: "Account deleted" };

export default function Goodbye() {
  return (
    <Section>
      <Container>
        <EmptyState
          title="Your account is deleted"
          description="Your identity, cards, pictures and public page are gone. You are welcome back any time with a new account."
          action={
            <ButtonLink href="/" linkComponent={Link} variant="secondary">
              Back to the mirror
            </ButtonLink>
          }
        />
      </Container>
    </Section>
  );
}
