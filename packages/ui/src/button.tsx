import type { AnchorHTMLAttributes, ButtonHTMLAttributes, ComponentType } from "react";
import { cn } from "./cn";

type Variant = "primary" | "secondary" | "ghost";
type Size = "md" | "lg";

const base =
  "inline-flex items-center justify-center gap-2 rounded-pill font-semibold transition-colors " +
  "duration-200 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent " +
  "disabled:cursor-not-allowed disabled:opacity-50 aria-disabled:cursor-not-allowed aria-disabled:opacity-50";

const variants: Record<Variant, string> = {
  primary: "bg-accent text-on-accent hover:bg-accent-strong",
  secondary: "border border-border-strong text-text hover:border-accent hover:text-accent-strong",
  ghost: "text-muted hover:text-text",
};

const sizes: Record<Size, string> = { md: "min-h-11 px-5 text-sm", lg: "min-h-12 px-7 text-base" };

export function buttonClasses(variant: Variant = "primary", size: Size = "md", className?: string) {
  return cn(base, variants[variant], sizes[size], className);
}

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
  size?: Size;
}

export function Button({ variant, size, className, type = "button", ...rest }: ButtonProps) {
  return <button type={type} className={buttonClasses(variant, size, className)} {...rest} />;
}

export interface ButtonLinkProps extends AnchorHTMLAttributes<HTMLAnchorElement> {
  href: string;
  variant?: Variant;
  size?: Size;
  /** Router link component (e.g. next/link). Defaults to a plain anchor. */
  linkComponent?: ComponentType<AnchorHTMLAttributes<HTMLAnchorElement> & { href: string }>;
}

/** A link that looks like a button. Use for navigation; use Button for actions. */
export function ButtonLink({ variant, size, className, linkComponent, ...rest }: ButtonLinkProps) {
  const Link = linkComponent ?? "a";
  return <Link className={buttonClasses(variant, size, className)} {...rest} />;
}
