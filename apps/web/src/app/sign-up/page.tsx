import { Container, EmptyState, Section } from "@untold/ui";
import type { Metadata } from "next";
import { AuthForm } from "@/components/auth/AuthForm";
import { readPublicConfig } from "@/lib/config";

export const metadata: Metadata = { title: "Create account" };

function configured(): boolean {
  try {
    readPublicConfig();
    return true;
  } catch {
    return false;
  }
}

export default async function SignUpPage({
  searchParams,
}: {
  searchParams: Promise<{ next?: string }>;
}) {
  const { next } = await searchParams;
  return (
    <Section className="pt-12 sm:pt-20">
      <Container className="max-w-md">
        {configured() ? (
          <AuthForm mode="sign-up" next={next} />
        ) : (
          <EmptyState
            headingLevel="h2"
            title="Sign-up is not configured"
            description="This deployment has no Supabase connection yet. See docs/development/auth-setup.md."
          />
        )}
      </Container>
    </Section>
  );
}
