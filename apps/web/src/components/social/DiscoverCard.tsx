"use client";

import { Text } from "@untold/ui";
import Link from "next/link";
import { CardView } from "@/components/studio/CardView";
import { socialCopy as copy } from "@/copy/social";
import type { DiscoverItem } from "@/lib/api/types";
import { toRenderable } from "@/lib/public/card";
import {
  answerConnectionAction,
  blockAction,
  connectAction,
  endConnectionAction,
  followAction,
  unfollowAction,
} from "@/app/app/social/actions";
import { ActionButton } from "./ActionButton";
import { Person } from "./Person";

/**
 * One person in Discover. It shows only what their public page shows, why they appear, and the few
 * things you can do. Actions need your own published page; without one they are not rendered.
 */
export function DiscoverCard({ item, canAct }: { item: DiscoverItem; canAct: boolean }) {
  const name = item.display_name ?? `@${item.handle}`;
  const c = item.connection;
  const reasonsId = `why-${item.handle}`;
  return (
    <li className="rounded-card border border-border bg-surface p-5">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <Person person={item} size="lg" />
        <Link
          href={`/u/${item.handle}`}
          className="inline-flex min-h-11 items-center text-accent underline underline-offset-4 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
        >
          {copy.discover.viewPage}
          <span className="sr-only"> of {name}</span>
        </Link>
      </div>
      {item.introduction ? (
        <Text className="mt-3 font-display italic">&ldquo;{item.introduction}&rdquo;</Text>
      ) : null}
      <ul id={reasonsId} aria-label={`Why ${name} appears`} className="mt-3 flex flex-wrap gap-2">
        {item.reasons.map((r) => (
          <li
            key={r}
            className={`rounded-pill border px-3 py-1 text-sm ${item.shared_count > 0 ? "border-accent text-accent-strong" : "border-border-strong text-muted"}`}
          >
            {r}
          </li>
        ))}
      </ul>
      {item.cards.length > 0 ? (
        <section aria-label={`${copy.discover.cardsLabel}: ${name}`} className="mt-4">
          <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3">
            {item.cards.map((card) => (
              <li key={card.id}>
                <figure className="overflow-hidden rounded-card">
                  <CardView content={toRenderable(card)} audience="public" />
                </figure>
              </li>
            ))}
          </ul>
        </section>
      ) : null}
      {canAct ? (
        <div className="mt-4 flex flex-wrap items-start gap-3">
          {item.following ? (
            <ActionButton
              label={copy.actions.unfollow}
              action={() => unfollowAction(item.handle)}
            />
          ) : (
            <ActionButton
              label={copy.actions.follow}
              variant="primary"
              action={() => followAction(item.handle)}
            />
          )}
          {c.state === "none" || c.state === "declined" ? (
            c.state === "none" ? (
              <ActionButton
                label={copy.actions.connect}
                action={() => connectAction(item.handle)}
              />
            ) : (
              <Text size="small" tone="muted" className="self-center">
                {copy.connection.declined}
              </Text>
            )
          ) : c.state === "pending_out" && c.id ? (
            <ActionButton
              label={copy.actions.cancel}
              action={() => endConnectionAction(c.id as string)}
            />
          ) : c.state === "pending_in" && c.id ? (
            <>
              <ActionButton
                label={copy.actions.accept}
                variant="primary"
                action={() => answerConnectionAction(c.id as string, true)}
              />
              <ActionButton
                label={copy.actions.decline}
                action={() => answerConnectionAction(c.id as string, false)}
              />
            </>
          ) : c.state === "connected" ? (
            <Text size="small" className="self-center text-accent-strong">
              {copy.connection.connected}
            </Text>
          ) : null}
          <ActionButton
            label={copy.actions.block}
            confirm={copy.confirmBlock(name)}
            confirmLabel={`Yes, block ${name}`}
            action={() => blockAction(item.handle)}
          />
        </div>
      ) : null}
    </li>
  );
}
