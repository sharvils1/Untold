"use client";

import { Heading, Text } from "@untold/ui";
import { useRouter } from "next/navigation";
import {
  answerCircleRequestAction,
  deleteCircleAction,
  joinCircleAction,
  leaveCircleAction,
  removeCircleMemberAction,
  setCircleRoleAction,
  updateCircleAction,
} from "@/app/app/social/actions";
import { socialCopy as copy } from "@/copy/social";
import type { CircleDetail } from "@/lib/api/types";
import { ActionButton } from "./ActionButton";
import { CircleForm } from "./CircleForm";
import { Person } from "./Person";

/** A Circle for whoever is looking: a stranger with the link, a member, a moderator or the owner. */
export function CircleView({ circle, canAct }: { circle: CircleDetail; canAct: boolean }) {
  const router = useRouter();
  const role = circle.my_role;
  const mod = role === "owner" || role === "moderator";
  const owner = role === "owner";
  return (
    <div className="grid gap-8">
      <div className="grid gap-2">
        <Text size="small" tone="muted">
          {circle.visibility === "private" ? copy.circles.privateNote : "Public Circle"}
          {circle.member_count !== null ? `, ${copy.circles.members(circle.member_count)}` : ""}
          {role ? `, you are ${copy.circles.roles[role].toLowerCase()}` : ""}
        </Text>
        {circle.description ? <Text size="lead">{circle.description}</Text> : null}
      </div>

      <div className="flex flex-wrap items-start gap-3">
        {circle.my_state === "none" ? (
          canAct ? (
            <ActionButton
              variant="primary"
              label={
                circle.visibility === "public" ? copy.circles.joinPublic : copy.circles.joinPrivate
              }
              action={() => joinCircleAction(circle.id)}
            />
          ) : (
            <Text size="small" tone="muted">
              {copy.circles.needsPage}
            </Text>
          )
        ) : null}
        {circle.my_state === "requested" ? (
          <>
            <Text className="self-center text-accent-strong" role="status">
              Request sent. You will be told when it is answered.
            </Text>
            <ActionButton
              label={copy.circles.withdraw}
              action={() => leaveCircleAction(circle.id)}
            />
          </>
        ) : null}
        {role && !owner ? (
          <ActionButton
            label={copy.circles.leave}
            confirm={copy.circles.leaveConfirm}
            confirmLabel="Yes, leave"
            action={() => leaveCircleAction(circle.id)}
          />
        ) : null}
        {owner ? (
          <ActionButton
            label={copy.circles.delete}
            confirm={copy.circles.deleteConfirm}
            confirmLabel="Yes, delete it"
            action={() => deleteCircleAction(circle.id)}
            onDone={() => router.push("/app/circles")}
          />
        ) : null}
      </div>

      {circle.visibility === "private" && owner ? (
        <Text size="small" tone="muted">
          {copy.circles.shareLink}: <code className="break-all">/app/circles/{circle.id}</code>
        </Text>
      ) : null}

      {owner ? (
        <section aria-labelledby="edit-title" className="grid gap-3">
          <Heading as="h2" size="heading" id="edit-title">
            Edit
          </Heading>
          <CircleForm
            initial={{
              name: circle.name,
              description: circle.description,
              visibility: circle.visibility,
            }}
            action={(body) => updateCircleAction(circle.id, body)}
            submitLabel={copy.circles.form.save}
          />
        </section>
      ) : null}

      {mod && circle.requests ? (
        <section aria-labelledby="requests-title" className="grid gap-3">
          <Heading as="h2" size="heading" id="requests-title">
            {copy.circles.requests}
          </Heading>
          {circle.requests.length === 0 ? (
            <Text tone="muted">{copy.circles.noRequests}</Text>
          ) : (
            <ul className="grid gap-3 md:grid-cols-2">
              {circle.requests.map((r) => (
                <li
                  key={r.id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-card border border-border bg-surface p-4"
                >
                  <Person person={r.person} />
                  <div className="flex flex-wrap gap-2">
                    <ActionButton
                      variant="primary"
                      label={copy.circles.approve}
                      action={() => answerCircleRequestAction(r.id, true)}
                    />
                    <ActionButton
                      label={copy.circles.deny}
                      action={() => answerCircleRequestAction(r.id, false)}
                    />
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>
      ) : null}

      <section aria-labelledby="members-title" className="grid gap-3">
        <Heading as="h2" size="heading" id="members-title">
          {copy.circles.membersHeading}
        </Heading>
        {circle.members === null ? (
          <Text tone="muted">{copy.circles.membersHidden}</Text>
        ) : (
          <ul className="grid gap-3 md:grid-cols-2">
            {circle.members.map((m, i) => (
              <li
                key={m.member_id ?? `${m.person?.handle ?? "gone"}-${i}`}
                className="grid gap-3 rounded-card border border-border bg-surface p-4"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  {m.person ? (
                    <Person person={m.person} />
                  ) : (
                    <Text tone="muted">{copy.people.removedPerson}</Text>
                  )}
                  <span className="rounded-pill border border-border-strong px-2.5 py-0.5 text-xs text-muted">
                    {copy.circles.roles[m.role]}
                  </span>
                </div>
                {m.member_id && m.role !== "owner" && (owner || m.role === "member") ? (
                  <div className="flex flex-wrap items-start gap-2">
                    <ActionButton
                      label={copy.circles.removeMember}
                      action={() => removeCircleMemberAction(m.member_id as string, false)}
                    />
                    <ActionButton
                      label={copy.circles.banMember}
                      confirm={copy.circles.banConfirm}
                      confirmLabel="Yes, remove and ban"
                      action={() => removeCircleMemberAction(m.member_id as string, true)}
                    />
                    {owner ? (
                      <ActionButton
                        label={
                          m.role === "moderator"
                            ? copy.circles.makeMember
                            : copy.circles.makeModerator
                        }
                        action={() =>
                          setCircleRoleAction(
                            m.member_id as string,
                            m.role === "moderator" ? "member" : "moderator",
                          )
                        }
                      />
                    ) : null}
                  </div>
                ) : null}
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}
