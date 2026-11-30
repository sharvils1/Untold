"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { ResponsiveNav } from "@untold/ui";
import { nav } from "@/copy/haunted";

export function SiteNav() {
  const pathname = usePathname();
  return <ResponsiveNav label="Primary" items={nav} currentPath={pathname} linkComponent={Link} />;
}
