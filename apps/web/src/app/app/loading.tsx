import { Container, LoadingState, Section } from "@untold/ui";

export default function Loading() {
  return (
    <Section>
      <Container>
        <LoadingState title="Polishing the glass" description="Loading your reflection." />
      </Container>
    </Section>
  );
}
