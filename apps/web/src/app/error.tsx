"use client";

import { Button, Container, ErrorState, Section } from "@untold/ui";

export default function ErrorBoundary({ reset }: { error: Error; reset: () => void }) {
  return (
    <Section>
      <Container>
        <ErrorState
          title="The mirror clouded over"
          description="Something went wrong on our side. Nothing you did caused this."
          action={<Button onClick={reset}>Try again</Button>}
        />
      </Container>
    </Section>
  );
}
