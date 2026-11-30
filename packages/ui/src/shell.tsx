"use client";

import {
  useEffect,
  useId,
  useRef,
  useState,
  type AnchorHTMLAttributes,
  type ComponentType,
  type ReactNode,
} from "react";
import { cn } from "./cn";
import { Container } from "./layout";

export interface NavItem {
  href: string;
  label: string;
}

type LinkComponent = ComponentType<AnchorHTMLAttributes<HTMLAnchorElement> & { href: string }>;

export interface ResponsiveNavProps {
  items: readonly NavItem[];
  /** Pathname of the current page, used for aria-current. */
  currentPath?: string;
  /** Accessible name of the navigation landmark. */
  label: string;
  linkComponent?: LinkComponent;
}

const linkClass =
  "inline-flex min-h-11 items-center rounded-pill px-4 text-sm font-medium text-muted transition-colors duration-200 " +
  "hover:text-text aria-[current=page]:text-accent-strong focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent";

/** Inline links from md up; a disclosure menu below md. Escape closes and returns focus. */
export function ResponsiveNav({ items, currentPath, label, linkComponent }: ResponsiveNavProps) {
  const Link: LinkComponent | "a" = linkComponent ?? "a";
  const [open, setOpen] = useState(false);
  const menuId = useId();
  const toggleRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setOpen(false);
        toggleRef.current?.focus();
      }
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [open]);

  const current = (href: string) => (href === currentPath ? ("page" as const) : undefined);

  return (
    <nav aria-label={label} className="relative">
      <ul className="hidden items-center gap-1 lg:flex">
        {items.map((item) => (
          <li key={item.href}>
            <Link href={item.href} aria-current={current(item.href)} className={linkClass}>
              {item.label}
            </Link>
          </li>
        ))}
      </ul>

      <button
        ref={toggleRef}
        type="button"
        aria-expanded={open}
        aria-controls={menuId}
        onClick={() => setOpen((v) => !v)}
        className="inline-flex min-h-11 items-center gap-2 rounded-pill border border-border-strong px-4 text-sm font-medium text-text focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent lg:hidden"
      >
        {open ? "Close" : "Menu"}
      </button>

      <ul
        id={menuId}
        hidden={!open}
        className="absolute right-0 top-full z-20 mt-2 w-56 flex-col gap-1 rounded-card border border-border bg-surface-raised p-2 shadow-xl lg:hidden [&:not([hidden])]:flex"
      >
        {items.map((item) => (
          <li key={item.href}>
            <Link
              href={item.href}
              aria-current={current(item.href)}
              onClick={() => setOpen(false)}
              className={cn(linkClass, "w-full")}
            >
              {item.label}
            </Link>
          </li>
        ))}
      </ul>
    </nav>
  );
}

export interface AppShellProps {
  brand: ReactNode;
  nav: ReactNode;
  footer?: ReactNode;
  children: ReactNode;
}

/** Page frame: skip link, header with brand and nav, main landmark, footer. */
export function AppShell({ brand, nav, footer, children }: AppShellProps) {
  return (
    <div className="flex min-h-dvh flex-col">
      <a
        href="#main"
        className="sr-only focus:not-sr-only focus:fixed focus:left-4 focus:top-4 focus:z-50 focus:rounded-pill focus:bg-accent focus:px-4 focus:py-2 focus:text-on-accent focus:outline-2 focus:outline-offset-2 focus:outline-text"
      >
        Skip to content
      </a>
      <header className="sticky top-0 z-30 border-b border-border/70 bg-bg/85 backdrop-blur">
        <Container className="flex h-16 items-center justify-between">
          {brand}
          {nav}
        </Container>
      </header>
      <main id="main" className="flex-1">
        {children}
      </main>
      {footer ? (
        <footer className="border-t border-border/70 py-8">
          <Container>{footer}</Container>
        </footer>
      ) : null}
    </div>
  );
}
