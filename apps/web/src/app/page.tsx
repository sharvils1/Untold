import { CardPreview, Hero, Journey, Promises } from "@/components/HomeSections";
import { isSignedIn } from "@/lib/auth/session";

export default async function HomePage() {
  const signedIn = await isSignedIn();
  return (
    <>
      <Hero signedIn={signedIn} />
      <Journey />
      <Promises />
      <CardPreview />
    </>
  );
}
