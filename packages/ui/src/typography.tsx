import type { ElementType, HTMLAttributes, ReactNode } from "react";
import { cn } from "./cn";

type HeadingLevel = "h1" | "h2" | "h3" | "h4";
type HeadingSize = "display" | "title" | "heading" | "subheading";

const headingSizes: Record<HeadingSize, string> = {
  display: "text-4xl sm:text-5xl lg:text-7xl leading-[1.05] tracking-tight",
  title: "text-3xl sm:text-4xl lg:text-5xl leading-tight tracking-tight",
  heading: "text-2xl sm:text-3xl leading-snug",
  subheading: "text-xl leading-snug",
};

export interface HeadingProps extends HTMLAttributes<HTMLHeadingElement> {
  /** Semantic level. Visual size is independent so the outline stays correct. */
  as?: HeadingLevel;
  size?: HeadingSize;
  children: ReactNode;
}

export function Heading({
  as = "h2",
  size = "heading",
  className,
  children,
  ...rest
}: HeadingProps) {
  const Tag: ElementType = as;
  return (
    <Tag
      className={cn("font-display font-medium text-text", headingSizes[size], className)}
      {...rest}
    >
      {children}
    </Tag>
  );
}

export interface TextProps extends HTMLAttributes<HTMLParagraphElement> {
  tone?: "default" | "muted";
  size?: "base" | "lead" | "small";
  children: ReactNode;
}

const textSizes = {
  base: "text-base leading-relaxed",
  lead: "text-lg sm:text-xl leading-relaxed",
  small: "text-sm leading-relaxed",
};

export function Text({ tone = "default", size = "base", className, children, ...rest }: TextProps) {
  return (
    <p
      className={cn(tone === "muted" ? "text-muted" : "text-text", textSizes[size], className)}
      {...rest}
    >
      {children}
    </p>
  );
}

/** Small uppercase label that sits above a heading. */
export function Eyebrow({ className, children, ...rest }: HTMLAttributes<HTMLParagraphElement>) {
  return (
    <p
      className={cn("text-xs font-semibold uppercase tracking-[0.28em] text-accent", className)}
      {...rest}
    >
      {children}
    </p>
  );
}
