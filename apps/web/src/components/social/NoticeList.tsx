"use client";

import { Heading, Text } from "@untold/ui";
import Link from "next/link";
import { markReadAction } from "@/app/app/social/actions";
import { socialCopy as copy } from "@/copy/social";
import type { Notices } from "@/lib/api/types";
import { ActionButton } from "./ActionButton";

const when = (iso: string) =>
  new Date(iso).toLocaleString("en-GB", {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone: "UTC",
  }) + " UTC";

/** In-app notices only: no email, no push. Each names its actor by public handle. */
export function NoticeList({ notices }: { notices: Notices }) {
  return (
    <section aria-labelledby="notices-title" className="grid gap-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Heading as="h2" size="heading" id="notices-title">
          {copy.people.notices}
          {notices.unread > 0 ? (
            <span className="ml-3 rounded-pill border border-accent px-2.5 py-0.5 align-middle font-sans text-sm text-accent-strong">
              {notices.unread} new
            </span>
          ) : null}
        </Heading>
        {notices.unread > 0 ? (
          <ActionButton label={copy.people.markRead} action={markReadAction} />
        ) : null}
      </div>
      {notices.items.length === 0 ? (
        <Text tone="muted">{copy.people.noNotices}</Text>
      ) : (
        <ul className="grid gap-2">
          {notices.items.map((n) => {
            const who = n.actor.display_name ?? `@${n.actor.handle}`;
            const text =
              n.kind === "circle_join_request" || n.kind === "circle_request_approved"
                ? copy.notice[n.kind](who, n.circle?.name ?? "a Circle")
                : copy.notice[n.kind](who);
            return (
              <li
                key={n.id}
                className={`flex flex-wrap items-baseline justify-between gap-2 rounded-card border p-3 ${n.read ? "border-border text-muted" : "border-accent bg-surface-raised text-text"}`}
              >
                <span>
                  {n.circle ? (
                    <Link
                      href={`/app/circles/${n.circle.id}`}
                      className="underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
                    >
                      {text}
                    </Link>
                  ) : (
                    <Link
                      href={`/u/${n.actor.handle}`}
                      className="underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
                    >
                      {text}
                    </Link>
                  )}
                  {n.read ? null : <span className="sr-only"> (new)</span>}
                </span>
                <span className="text-sm text-muted">{when(n.created_at)}</span>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
