"use client";

import { Heading, Text } from "@untold/ui";
import {
  answerConnectionAction,
  endConnectionAction,
  followAction,
  unblockAction,
  unfollowAction,
} from "@/app/app/social/actions";
import { socialCopy as copy } from "@/copy/social";
import type { PeopleKind, Related } from "@/lib/api/types";
import { ActionButton } from "./ActionButton";
import { Person } from "./Person";

/** One list of people with the actions that make sense for it. Empty lists say so. */
export function PeopleSection({ kind, items }: { kind: PeopleKind; items: Related[] }) {
  const id = `people-${kind}`;
  return (
    <section aria-labelledby={id} className="grid gap-3">
      <Heading as="h2" size="heading" id={id}>
        {copy.people.sections[kind]}
        {items.length > 0 ? (
          <span className="ml-3 font-sans text-base text-muted">{items.length}</span>
        ) : null}
      </Heading>
      {items.length === 0 ? (
        <Text tone="muted">{copy.people.empty[kind]}</Text>
      ) : (
        <ul className="grid gap-3 md:grid-cols-2">
          {items.map((r, i) => {
            const person = r.person;
            const name = person ? (person.display_name ?? `@${person.handle}`) : "this person";
            return (
              <li
                key={r.id ?? person?.handle ?? i}
                className="flex flex-wrap items-center justify-between gap-3 rounded-card border border-border bg-surface p-4"
              >
                {person ? (
                  <Person person={person} />
                ) : (
                  <Text tone="muted">{copy.people.removedPerson}</Text>
                )}
                <div className="flex flex-wrap items-start gap-2">
                  {kind === "requests_in" && r.id ? (
                    <>
                      <ActionButton
                        label={copy.actions.accept}
                        variant="primary"
                        action={() => answerConnectionAction(r.id as string, true)}
                      />
                      <ActionButton
                        label={copy.actions.decline}
                        action={() => answerConnectionAction(r.id as string, false)}
                      />
                    </>
                  ) : null}
                  {kind === "requests_out" && r.id ? (
                    <ActionButton
                      label={copy.actions.cancel}
                      action={() => endConnectionAction(r.id as string)}
                    />
                  ) : null}
                  {kind === "connections" && r.id ? (
                    <ActionButton
                      label={copy.actions.remove}
                      confirm={copy.confirmRemove(name)}
                      confirmLabel="Yes, remove"
                      action={() => endConnectionAction(r.id as string)}
                    />
                  ) : null}
                  {kind === "following" && person ? (
                    <ActionButton
                      label={copy.actions.unfollow}
                      action={() => unfollowAction(person.handle)}
                    />
                  ) : null}
                  {kind === "followers" && person ? (
                    <ActionButton
                      label={copy.actions.follow}
                      action={() => followAction(person.handle)}
                    />
                  ) : null}
                  {kind === "blocked" && r.id ? (
                    <ActionButton
                      label={copy.actions.unblock}
                      action={() => unblockAction(r.id as string)}
                    />
                  ) : null}
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
