import { ButtonLink, Container, EmptyState, Section } from "@untold/ui";
import Link from "next/link";

export default function NotFound() {
  return (
    <Section>
      <Container>
        <EmptyState
          title="This reflection does not exist"
          description="The page you were looking for is not here."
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
