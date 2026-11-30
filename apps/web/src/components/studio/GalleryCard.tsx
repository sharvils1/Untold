import Link from "next/link";
import { studioCopy } from "@/copy/haunted";
import type { CardRecord } from "@/lib/api/types";
import { badge } from "@/components/identity/AttributeCard";
import { CardView } from "./CardView";

const lock = (
  <svg
    aria-hidden="true"
    viewBox="0 0 24 24"
    className="size-3.5"
    fill="none"
    stroke="currentColor"
    strokeWidth="2"
  >
    <rect x="5" y="11" width="14" height="9" rx="2" />
    <path d="M8 11V8a4 4 0 0 1 8 0v3" />
  </svg>
);

export function CardBadges({ card }: { card: CardRecord }) {
  return (
    <div className="flex flex-wrap items-center gap-2">
      <span className={`${badge} inline-flex items-center gap-1 border-border-strong text-muted`}>
        {lock}
        Private
      </span>
      {card.freshness === "outdated" ? (
        <span className={`${badge} border-accent-2 text-accent-2`}>{studioCopy.outdated}</span>
      ) : null}
      {card.revision > 1 ? (
        <span className={`${badge} border-border-strong text-muted`}>Revision {card.revision}</span>
      ) : null}
    </div>
  );
}

/** One card in the gallery. The whole card is a single link: one tab stop, one accessible name. */
export function GalleryCard({ card }: { card: CardRecord }) {
  return (
    <article className="grid gap-3">
      <Link
        href={`/app/studio/${card.id}`}
        aria-label={`Open the card ${card.content.title}`}
        className="group block rounded-card focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-accent"
      >
        <span className="block rounded-card shadow-[0_24px_60px_-28px_var(--purple)] motion-safe:transition-transform motion-safe:duration-200 motion-safe:group-hover:-translate-y-1 motion-safe:group-focus-visible:-translate-y-1">
          <CardView content={card.content} />
        </span>
      </Link>
      <CardBadges card={card} />
    </article>
  );
}
