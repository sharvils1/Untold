import { Container, Eyebrow, Heading, Section, Text } from "@untold/ui";
import Link from "next/link";
import { demoCopy } from "@/copy/judge-demo";
import { demoHref } from "@/lib/judge/demo-world";
import { HALLOWEEN_CHARACTERS, HALLOWEEN_LABEL } from "@/lib/judge/halloween";
import { PortraitImage } from "./PortraitImage";

/**
 * The Halloween costume showcase: six costume characters, each worn by one fictional demo person,
 * each linking to that person's read-only profile. Static data, so it works with or without the
 * API. The artwork is labelled as pre-made. It is not output of the live avatar pipeline.
 */
export function CostumeShowcase({ path }: { path: string | null }) {
  return (
    <Section
      id="costume-showcase"
      aria-labelledby="costume-title"
      className="scroll-mt-20 pb-8 pt-0 sm:pt-0"
    >
      <Container>
        <div className="rounded-card border border-accent/60 bg-linear-to-b from-surface-raised to-bg-deep p-5 shadow-[0_30px_80px_-40px_var(--purple)] sm:p-8">
          <div className="grid max-w-3xl gap-2">
            <Eyebrow>{demoCopy.showcase.eyebrow}</Eyebrow>
            <Heading as="h2" size="heading" id="costume-title">
              {demoCopy.showcase.title}
            </Heading>
            <Text tone="muted">{demoCopy.showcase.lead}</Text>
          </div>
          <ul className="mt-6 grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {HALLOWEEN_CHARACTERS.map((x) => (
              <li key={x.key}>
                <figure className="grid h-full gap-3 rounded-card border border-border bg-surface p-4">
                  <div className="aspect-square w-full overflow-hidden rounded-t-[999px] rounded-b-[2rem] border-2 border-accent/70 bg-surface-raised">
                    <PortraitImage
                      src={x.image}
                      alt={x.alt}
                      size={640}
                      initial={x.person.charAt(0).toUpperCase()}
                    />
                  </div>
                  <figcaption className="grid gap-2">
                    <Heading as="h3" size="subheading">
                      {x.character}
                    </Heading>
                    <Text size="small">{x.description}</Text>
                    <p className="w-fit rounded-pill border border-accent-2 px-3 py-0.5 text-xs text-muted">
                      {HALLOWEEN_LABEL}
                    </p>
                    <Link
                      href={demoHref(`people/${x.handle}`, path)}
                      className="inline-flex min-h-11 items-center text-accent underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
                    >
                      Meet {x.person}, a fictional profile
                    </Link>
                  </figcaption>
                </figure>
              </li>
            ))}
          </ul>
          <Text tone="muted" size="small" className="mt-5 max-w-3xl">
            {demoCopy.showcase.honesty}
          </Text>
        </div>
      </Container>
    </Section>
  );
}
