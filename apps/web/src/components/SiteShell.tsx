import { AppShell, Text } from "@untold/ui";
import type { ReactNode } from "react";
import { brand } from "@/copy/haunted";
import { Brand } from "./Brand";
import { SiteNav } from "./SiteNav";

export function SiteShell({ children }: { children: ReactNode }) {
  return (
    <AppShell
      brand={<Brand />}
      nav={<SiteNav />}
      footer={
        <Text tone="muted" size="small">
          {brand.name}. {brand.tagline}
        </Text>
      }
    >
      {children}
    </AppShell>
  );
}
