import Link from "next/link";
import { DemoBadge } from "@/components/DemoBadge";
import type { SocialPerson } from "@/lib/api/types";
import { isDemoPerson } from "@/lib/demo";

/** A person as the public sees them: avatar or monogram, name, handle, link to their page. */
export function Person({ person, size = "md" }: { person: SocialPerson; size?: "md" | "lg" }) {
  const name = person.display_name ?? `@${person.handle}`;
  const box = size === "lg" ? "size-16" : "size-11";
  return (
    <div className="flex items-center gap-3">
      <div
        className={`${box} shrink-0 overflow-hidden rounded-t-[999px] rounded-b-lg border border-accent/70 bg-surface-raised`}
      >
        {person.has_avatar ? (
          // eslint-disable-next-line @next/next/no-img-element
          <img
            src={`/u/${person.handle}/avatar`}
            alt={`Portrait of ${name}`}
            width={64}
            height={64}
            loading="lazy"
            className="size-full object-cover"
          />
        ) : (
          <div
            aria-hidden="true"
            className="flex size-full items-center justify-center font-display text-lg text-accent"
          >
            {person.handle.charAt(0).toUpperCase()}
          </div>
        )}
      </div>
      <div className="min-w-0">
        <Link
          href={`/u/${person.handle}`}
          className="block truncate font-display text-lg text-text underline-offset-4 hover:underline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
        >
          {name}
        </Link>
        {person.display_name ? (
          <p className="truncate text-sm text-muted">@{person.handle}</p>
        ) : null}
        {isDemoPerson(person.handle) ? <DemoBadge /> : null}
      </div>
    </div>
  );
}
