import type { Metadata } from "next";
import {
  Button,
  ButtonLink,
  Card,
  Container,
  EmptyState,
  ErrorState,
  Eyebrow,
  Heading,
  IdentityCardFrame,
  Input,
  LoadingState,
  Section,
  Stack,
  Text,
} from "@untold/ui";

export const metadata: Metadata = {
  title: "Design reference",
  description: "Shared UNTOLD interface components.",
  robots: { index: false },
};

const swatches = [
  ["bg", "bg-bg"],
  ["surface", "bg-surface"],
  ["surface-raised", "bg-surface-raised"],
  ["purple", "bg-purple"],
  ["accent (antique gold)", "bg-accent"],
  ["accent-2 (burnt orange)", "bg-accent-2"],
  ["danger", "bg-danger"],
] as const;

export default function DesignPage() {
  return (
    <Section>
      <Container>
        <Stack gap="lg">
          <Stack>
            <Eyebrow>Design reference</Eyebrow>
            <Heading as="h1" size="title">
              Shared components
            </Heading>
            <Text tone="muted" size="lead">
              The primitives every screen is built from. This page shows static states only and
              holds no user data.
            </Text>
          </Stack>

          <Stack aria-labelledby="d-type" role="group">
            <Heading id="d-type" size="heading">
              Colour and type
            </Heading>
            <ul className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              {swatches.map(([name, cls]) => (
                <li key={name} className="flex items-center gap-3">
                  <span
                    aria-hidden="true"
                    className={`size-8 rounded-card border border-border ${cls}`}
                  />
                  <Text size="small" tone="muted">
                    {name}
                  </Text>
                </li>
              ))}
            </ul>
            <Heading as="h3" size="display">
              Display serif
            </Heading>
            <Text>Body text in the sans face, set for comfortable reading.</Text>
            <Text tone="muted">Muted text for supporting detail.</Text>
          </Stack>

          <Stack role="group" aria-labelledby="d-buttons">
            <Heading id="d-buttons" size="heading">
              Buttons
            </Heading>
            <div className="flex flex-wrap gap-3">
              <Button>Primary</Button>
              <Button variant="secondary">Secondary</Button>
              <Button variant="ghost">Ghost</Button>
              <Button disabled>Disabled</Button>
              <ButtonLink href="/" variant="secondary">
                Link styled as button
              </ButtonLink>
            </div>
          </Stack>

          <Stack role="group" aria-labelledby="d-inputs">
            <Heading id="d-inputs" size="heading">
              Inputs
            </Heading>
            <div className="grid gap-4 sm:grid-cols-2">
              <Input label="Display name" hint="Shown only if you choose to publish it." />
              <Input
                label="Handle"
                defaultValue="no spaces"
                error="Handles cannot contain spaces."
              />
            </div>
          </Stack>

          <Stack role="group" aria-labelledby="d-cards">
            <Heading id="d-cards" size="heading">
              Cards and identity card frame
            </Heading>
            <div className="grid items-start gap-6 md:grid-cols-2">
              <Card>
                <Heading as="h3" size="subheading">
                  Surface card
                </Heading>
                <Text tone="muted" className="mt-2">
                  Groups related content on the page background.
                </Text>
              </Card>
              <IdentityCardFrame label="Empty identity card frame">
                <EmptyState
                  headingLevel="h3"
                  className="h-full justify-center border-0 bg-transparent"
                  title="No card yet"
                  description="The frame lays out whatever the card renderer provides."
                />
              </IdentityCardFrame>
            </div>
          </Stack>

          <Stack role="group" aria-labelledby="d-states">
            <Heading id="d-states" size="heading">
              Loading, error and empty states
            </Heading>
            <div className="grid gap-4 md:grid-cols-3">
              <LoadingState headingLevel="h3" description="This is a static example." />
              <ErrorState
                headingLevel="h3"
                title="Something went wrong"
                description="This is a static example."
              />
              <EmptyState
                headingLevel="h3"
                title="Nothing here yet"
                description="This is a static example."
              />
            </div>
          </Stack>
        </Stack>
      </Container>
    </Section>
  );
}
