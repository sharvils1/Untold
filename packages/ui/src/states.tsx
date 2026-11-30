import type { ReactNode } from "react";
import { cn } from "./cn";
import { Heading, Text } from "./typography";

interface StateProps {
  title: string;
  description?: string;
  action?: ReactNode;
  className?: string;
}

const frame =
  "flex flex-col items-center gap-3 rounded-card border border-border bg-surface px-6 py-12 text-center";

/** Shown while content is loading. Announced politely to assistive tech. */
export function LoadingState({
  title = "Gathering the mist",
  description,
  className,
}: Partial<StateProps>) {
  return (
    <div role="status" aria-live="polite" className={cn(frame, className)}>
      <span
        aria-hidden="true"
        className="untold-spin size-8 rounded-full border-2 border-border border-t-accent"
      />
      <Heading as="h2" size="subheading">
        {title}
      </Heading>
      {description ? (
        <Text tone="muted" size="small">
          {description}
        </Text>
      ) : null}
    </div>
  );
}

/** Shown when something failed. Announced assertively. The action must really retry or recover. */
export function ErrorState({ title, description, action, className }: StateProps) {
  return (
    <div role="alert" className={cn(frame, "border-danger/60", className)}>
      <Heading as="h2" size="subheading">
        {title}
      </Heading>
      {description ? (
        <Text tone="muted" size="small">
          {description}
        </Text>
      ) : null}
      {action}
    </div>
  );
}

/** Shown when there is honestly nothing yet. Never fill it with invented data. */
export function EmptyState({ title, description, action, className }: StateProps) {
  return (
    <div className={cn(frame, "border-dashed", className)}>
      <Heading as="h2" size="subheading">
        {title}
      </Heading>
      {description ? (
        <Text tone="muted" size="small">
          {description}
        </Text>
      ) : null}
      {action}
    </div>
  );
}
