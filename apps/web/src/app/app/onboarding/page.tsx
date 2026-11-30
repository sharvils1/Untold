import { Container, Section } from "@untold/ui";
import type { Metadata } from "next";
import { failureView } from "@/components/ApiFailure";
import { OnboardingExperience } from "@/components/onboarding/OnboardingExperience";
import { api } from "@/lib/api/client";
import { saveProfileAction } from "./actions";

export const metadata: Metadata = { title: "Approach the mirror" };
export const dynamic = "force-dynamic";

export default async function OnboardingPage() {
  let me, catalog;
  try {
    [me, catalog] = await Promise.all([api.getMe(), api.getInterests()]);
  } catch (error) {
    return failureView(error, "/app/onboarding");
  }
  return (
    <Section className="pt-10 sm:pt-16">
      <Container>
        <OnboardingExperience
          initial={{
            displayName: me.display_name ?? "",
            introduction: me.introduction ?? "",
            interests: me.interests,
          }}
          catalog={catalog}
          firstTime={me.onboarded_at === null}
          save={saveProfileAction}
        />
      </Container>
    </Section>
  );
}
