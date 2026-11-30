import type { Metadata, Viewport } from "next";
import localFont from "next/font/local";
import type { ReactNode } from "react";
import { SiteShell } from "@/components/SiteShell";
import { brand } from "@/copy/haunted";
import { isSignedIn } from "@/lib/auth/session";
import "./globals.css";

const display = localFont({
  src: "../fonts/fraunces-latin-wght-normal.woff2",
  variable: "--font-display-face",
  weight: "100 900",
  display: "swap",
  fallback: ["Iowan Old Style", "Palatino Linotype", "Georgia", "serif"],
});
const body = localFont({
  src: "../fonts/inter-latin-wght-normal.woff2",
  variable: "--font-body-face",
  weight: "100 900",
  display: "swap",
  fallback: ["ui-sans-serif", "system-ui", "Segoe UI", "sans-serif"],
});

export const metadata: Metadata = {
  title: { default: `${brand.name}: the Haunted Mirror`, template: `%s | ${brand.name}` },
  description: brand.tagline,
};

export const viewport: Viewport = { themeColor: "#0a1020", colorScheme: "dark" };

export default async function RootLayout({ children }: { children: ReactNode }) {
  const signedIn = await isSignedIn();
  return (
    <html lang="en" className={`${display.variable} ${body.variable}`}>
      <body>
        <SiteShell signedIn={signedIn}>{children}</SiteShell>
      </body>
    </html>
  );
}
