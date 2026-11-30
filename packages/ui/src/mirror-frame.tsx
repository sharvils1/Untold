import type { HTMLAttributes, ReactNode } from "react";
import { cn } from "./cn";

export interface MirrorFrameProps extends HTMLAttributes<HTMLDivElement> {
  children?: ReactNode;
}

/**
 * Arched, gilded frame with a glass interior. Decorative chrome only: children
 * carry all meaning. Effects are CSS and respect prefers-reduced-motion.
 */
export function MirrorFrame({ className, children, ...rest }: MirrorFrameProps) {
  return (
    <div
      className={cn(
        "relative isolate overflow-hidden rounded-t-[999px] rounded-b-[2rem] border-2 border-accent/70",
        "bg-linear-to-b from-surface-raised via-surface to-bg-deep",
        "shadow-[0_0_0_6px_var(--bg),0_0_0_7px_var(--border-strong),0_30px_80px_-20px_var(--purple)]",
        className,
      )}
      {...rest}
    >
      <div
        aria-hidden="true"
        className="untold-fog pointer-events-none absolute -inset-[10%] -z-10"
      />
      <div aria-hidden="true" className="untold-glint pointer-events-none absolute inset-0" />
      <div className="relative">{children}</div>
    </div>
  );
}
