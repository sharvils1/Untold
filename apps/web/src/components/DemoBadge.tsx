import { demoCopy } from "@/lib/demo";

/** A small, quiet label for seeded demo people. Rendered only when the caller decides it applies. */
export function DemoBadge() {
  return (
    <span
      title={demoCopy.badgeTitle}
      className="inline-flex items-center rounded-pill border border-border-strong px-2 py-0.5 text-xs text-muted"
    >
      {demoCopy.badge}
      <span className="sr-only">: {demoCopy.badgeTitle}</span>
    </span>
  );
}
