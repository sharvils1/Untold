import { Card, Heading, Text } from "@untold/ui";
import Link from "next/link";
import { identityCopy } from "@/copy/haunted";
import type { IdentityAttribute } from "@/lib/api/types";
import { confidenceLabel, identityBasisLabel } from "@/lib/extraction/format";

export const badge = "rounded-pill border px-2.5 py-0.5 text-xs font-medium";

/** Visibility is always shown as an icon and a word, never an icon alone. */
export function VisibilityBadge({ visibility }: { visibility: IdentityAttribute["visibility"] }) {
  const isPublic = visibility === "public";
  return (
    <span
      className={`${badge} inline-flex items-center gap-1 ${isPublic ? "border-accent text-accent-strong" : "border-border-strong text-muted"}`}
    >
      <svg
        aria-hidden="true"
        viewBox="0 0 24 24"
        className="size-3.5"
        fill="none"
        stroke="currentColor"
        strokeWidth="2"
      >
        {isPublic ? (
          <>
            <circle cx="12" cy="12" r="9" />
            <path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18" />
          </>
        ) : (
          <>
            <rect x="5" y="11" width="14" height="9" rx="2" />
            <path d="M8 11V8a4 4 0 0 1 8 0v3" />
          </>
        )}
      </svg>
      {identityCopy.visibility[visibility]}
    </span>
  );
}

export function AttributeCard({ attribute: a }: { attribute: IdentityAttribute }) {
  const lost = a.support === "source_rejected" || a.support === "source_deleted";
  return (
    <Card tone="raised" aria-label={`Identity: ${a.label}`}>
      <div className="flex flex-wrap items-center gap-2">
        <VisibilityBadge visibility={a.visibility} />
        <span
          className={`${badge} ${a.basis === "inferred" ? "border-accent-2 text-accent-2" : "border-accent text-accent-strong"}`}
        >
          {identityBasisLabel(a.basis)}
        </span>
        {a.status === "edited" ? (
          <span className={`${badge} border-border-strong text-muted`}>Edited by you</span>
        ) : null}
        {lost ? (
          <span className={`${badge} border-accent-2 text-accent-2`}>
            {identityCopy.support[a.support]}
          </span>
        ) : null}
      </div>
      <Heading as="h3" size="subheading" className="mt-3">
        {a.label}
      </Heading>
      <Text className="mt-1">{a.value}</Text>
      <Text size="small" tone="muted" className="mt-2">
        {identityCopy.support[a.support]}
        {a.confidence !== null ? `, ${confidenceLabel(a.confidence)} confidence` : ""}.
      </Text>
      <div className="mt-4">
        <Link
          href={`/app/identity/${a.id}`}
          className="inline-flex min-h-11 items-center text-accent underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
          aria-label={`Inspect ${a.label}`}
        >
          Inspect and edit
        </Link>
      </div>
    </Card>
  );
}
