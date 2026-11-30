import { Container, LoadingState, Section } from "@untold/ui";

export default function Loading() {
  return (
    <Section>
      <Container>
        <LoadingState description="One moment." />
      </Container>
    </Section>
  );
}
