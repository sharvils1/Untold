import { ButtonLink, Container, ErrorState, Section } from "@untold/ui";
import Link from "next/link";
import { redirect } from "next/navigation";
import { ApiError } from "@/lib/api/client";
import { ConfigurationError } from "@/lib/config";

/**
 * Turns a failed API or configuration call into either a redirect to sign-in (the session is gone
 * or rejected) or an honest error panel. It never renders an empty or invented result.
 */
export function failureView(error: unknown, returnTo: string) {
  if (error instanceof ApiError && (error.status === 401 || error.code === "unauthenticated")) {
    redirect(`/sign-in?next=${encodeURIComponent(returnTo)}`);
  }
  let title = "The mirror clouded over";
  let description = "Something went wrong on our side. Nothing you did caused this.";
  if (error instanceof ConfigurationError) {
    title = "The mirror is not configured";
    description = `This deployment is missing: ${error.missing.join(", ")}. See docs/development/auth-setup.md.`;
  } else if (error instanceof ApiError) {
    if (error.code === "api_unreachable" || error.status === 503) {
      title = "The mirror cannot be reached";
      description = "The service is not answering right now. Your data is safe. Try again shortly.";
    }
  } else {
    throw error;
  }
  return (
    <Section>
      <Container>
        <ErrorState
          title={title}
          description={description}
          action={
            <ButtonLink href={returnTo} linkComponent={Link} variant="secondary">
              Try again
            </ButtonLink>
          }
        />
      </Container>
    </Section>
  );
}
