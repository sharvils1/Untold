import type { HTMLAttributes } from "react";
import { cn } from "./cn";

export interface CardProps extends HTMLAttributes<HTMLDivElement> {
  tone?: "surface" | "raised";
}

export function Card({ tone = "surface", className, ...rest }: CardProps) {
  return (
    <div
      className={cn(
        "rounded-card border border-border p-6",
        tone === "raised" ? "bg-surface-raised" : "bg-surface",
        className,
      )}
      {...rest}
    />
  );
}
