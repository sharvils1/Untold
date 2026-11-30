import { AppShell, Text } from "@untold/ui";
import type { ReactNode } from "react";
import { brand, nav, navSignedIn } from "@/copy/haunted";
import { SignOutButton } from "./auth/SignOutButton";
import { Brand } from "./Brand";
import { SiteNav } from "./SiteNav";

export function SiteShell({
  children,
  signedIn = false,
}: {
  children: ReactNode;
  signedIn?: boolean;
}) {
  return (
    <AppShell
      brand={<Brand />}
      nav={
        <div className="flex items-center gap-2">
          <SiteNav items={signedIn ? navSignedIn : nav} />
          {signedIn ? <SignOutButton /> : null}
        </div>
      }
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
