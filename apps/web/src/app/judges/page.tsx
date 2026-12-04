import type { Metadata } from "next";
import { CostumeTeaser, HonestStrip, JudgeHero, PathGrid } from "@/components/judges/JudgeSections";
import { isSignedIn } from "@/lib/auth/session";

export const metadata: Metadata = {
  title: "For the judges",
  description: "Six guided paths through UNTOLD, an identity-first social network.",
};

export default async function JudgesPage() {
  const signedIn = await isSignedIn();
  return (
    <>
      <JudgeHero signedIn={signedIn} />
      <CostumeTeaser />
      <PathGrid />
      <HonestStrip />
    </>
  );
}
