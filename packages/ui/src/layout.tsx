import type { HTMLAttributes } from "react";
import { cn } from "./cn";

export function Container({ className, ...rest }: HTMLAttributes<HTMLDivElement>) {
  return <div className={cn("mx-auto w-full max-w-6xl px-5 sm:px-8", className)} {...rest} />;
}

export function Section({ className, ...rest }: HTMLAttributes<HTMLElement>) {
  return <section className={cn("py-16 sm:py-24", className)} {...rest} />;
}

const gaps = { sm: "gap-2", md: "gap-4", lg: "gap-8" } as const;

export interface StackProps extends HTMLAttributes<HTMLDivElement> {
  gap?: keyof typeof gaps;
}

export function Stack({ gap = "md", className, ...rest }: StackProps) {
  return <div className={cn("flex flex-col", gaps[gap], className)} {...rest} />;
}
