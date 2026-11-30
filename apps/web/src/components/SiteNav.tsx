"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { ResponsiveNav } from "@untold/ui";
import type { NavItem } from "@untold/ui";

export function SiteNav({ items }: { items: readonly NavItem[] }) {
  const pathname = usePathname();
  return (
    <ResponsiveNav label="Primary" items={items} currentPath={pathname} linkComponent={Link} />
  );
}
