import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { PathBody } from "@/components/judges/JudgeSections";
import { findPath, judgePaths } from "@/copy/judges";
import { isSignedIn } from "@/lib/auth/session";

type Params = { params: Promise<{ slug: string }> };

export const dynamicParams = false;

export function generateStaticParams() {
  return judgePaths.map((p) => ({ slug: p.slug }));
}

export async function generateMetadata({ params }: Params): Promise<Metadata> {
  const path = findPath((await params).slug);
  return path ? { title: `${path.name}: ${path.lens}`, description: path.tagline } : {};
}

export default async function JudgePathPage({ params }: Params) {
  const path = findPath((await params).slug);
  if (!path) notFound();
  return <PathBody path={path} signedIn={await isSignedIn()} />;
}
