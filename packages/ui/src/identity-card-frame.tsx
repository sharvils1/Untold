import type { HTMLAttributes, ReactNode } from "react";
import { cn } from "./cn";

export interface IdentityCardFrameProps extends HTMLAttributes<HTMLElement> {
  /** Artwork slot (generated backdrop or avatar). Optional and decorative. */
  artwork?: ReactNode;
  /** Visually hidden accessible name for the card. */
  label: string;
  children: ReactNode;
}

/**
 * Visual foundation of the identity card: portrait ratio, gilded border and
 * corner ornaments. It lays out whatever it is given and renders no identity
 * data itself. Deterministic text, stats and layout come from card-renderer
 * (spec 06).
 */
export function IdentityCardFrame({
  artwork,
  label,
  className,
  children,
  ...rest
}: IdentityCardFrameProps) {
  return (
    <article
      aria-label={label}
      className={cn(
        "relative isolate aspect-[5/7] w-full max-w-sm overflow-hidden rounded-card border-2 border-accent/70",
        "bg-linear-to-b from-surface-raised to-bg-deep p-6 shadow-[0_24px_60px_-24px_var(--purple)]",
        className,
      )}
      {...rest}
    >
      {artwork ? (
        <div aria-hidden="true" className="absolute inset-0 -z-10 opacity-60">
          {artwork}
        </div>
      ) : null}
      <Corner className="left-2 top-2" />
      <Corner className="right-2 top-2 rotate-90" />
      <Corner className="bottom-2 right-2 rotate-180" />
      <Corner className="bottom-2 left-2 -rotate-90" />
      <div className="flex h-full flex-col">{children}</div>
    </article>
  );
}

function Corner({ className }: { className: string }) {
  return (
    <svg
      aria-hidden="true"
      viewBox="0 0 24 24"
      className={cn("absolute size-6 text-accent", className)}
      fill="none"
      stroke="currentColor"
      strokeWidth="1.5"
    >
      <path d="M2 22V8C2 4.7 4.7 2 8 2h14M2 12c0-3 2-5 5-5h5" />
    </svg>
  );
}
