"use client";

import { Button, Heading, Input, Text } from "@untold/ui";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import type { IdentityActionResult } from "@/app/app/identity/actions";
import { identityCopy } from "@/copy/haunted";
import type { AttributeUpdate, IdentityAttribute } from "@/lib/api/types";

export interface AttributeEditorProps {
  attribute: IdentityAttribute;
  update: (id: string, body: AttributeUpdate) => Promise<IdentityActionResult>;
  remove: (id: string, version: number) => Promise<IdentityActionResult>;
  restore: (id: string, version: number) => Promise<IdentityActionResult>;
}

export function AttributeEditor({ attribute: a, update, remove, restore }: AttributeEditorProps) {
  const router = useRouter();
  const [label, setLabel] = useState(a.label);
  const [value, setValue] = useState(a.value);
  const [confirming, setConfirming] = useState(false);
  const [confirmingRemove, setConfirmingRemove] = useState(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const removed = a.status === "removed";
  const canBePublic = a.support === "authored" || a.support === "supported";

  async function send(work: () => Promise<IdentityActionResult>) {
    setPending(true);
    setError(null);
    try {
      const result = await work();
      if (result.ok) {
        setConfirming(false);
        setConfirmingRemove(false);
        router.refresh();
        return;
      }
      if (result.code === "unauthenticated") {
        router.replace(`/sign-in?next=/app/identity/${a.id}`);
        return;
      }
      setError(result.message);
      if (result.code === "stale") router.refresh();
    } catch {
      setError("The mirror could not be reached. Nothing was saved.");
    } finally {
      setPending(false);
    }
  }

  function saveText(event: FormEvent) {
    event.preventDefault();
    if (!label.trim() || !value.trim()) {
      setError("Both the label and the description need some text.");
      return;
    }
    void send(() => update(a.id, { expected_version: a.version, label, value }));
  }

  return (
    <div className="grid gap-8">
      {error ? (
        <p role="alert" className="rounded-card border border-danger/60 p-2 text-sm text-danger">
          {error}
        </p>
      ) : null}

      {removed ? (
        <section aria-labelledby="restore-h" className="grid gap-3">
          <Heading as="h2" size="subheading" id="restore-h">
            Removed
          </Heading>
          <Text size="small" tone="muted">
            This is out of your identity, your versions and every public view. Restoring it brings
            it back as private.
          </Text>
          <div>
            <Button disabled={pending} onClick={() => send(() => restore(a.id, a.version))}>
              Restore
            </Button>
          </div>
        </section>
      ) : (
        <>
          <section aria-labelledby="edit-h">
            <Heading as="h2" size="subheading" id="edit-h">
              Edit the wording
            </Heading>
            <form onSubmit={saveText} noValidate className="mt-3 grid max-w-xl gap-4">
              <Input label="Label" value={label} onChange={(e) => setLabel(e.target.value)} />
              <Input
                label="Description"
                value={value}
                onChange={(e) => setValue(e.target.value)}
                hint={
                  a.visibility === "public"
                    ? "Changing the wording makes this private again until you confirm it as public."
                    : undefined
                }
              />
              <div>
                <Button
                  type="submit"
                  disabled={pending || (label === a.label && value === a.value)}
                >
                  Save wording
                </Button>
              </div>
            </form>
          </section>

          <section aria-labelledby="vis-h">
            <Heading as="h2" size="subheading" id="vis-h">
              Who can see this
            </Heading>
            <Text size="small" tone="muted" className="mt-1 max-w-xl">
              {identityCopy.publicNote}
            </Text>
            {a.visibility === "public" ? (
              <div className="mt-3">
                <Text size="small" className="mb-3">
                  This is eligible for your public profile.
                </Text>
                <Button
                  variant="secondary"
                  disabled={pending}
                  onClick={() =>
                    send(() => update(a.id, { expected_version: a.version, visibility: "private" }))
                  }
                >
                  Make private
                </Button>
              </div>
            ) : confirming ? (
              <div
                role="group"
                aria-label={`Confirm making ${a.label} public`}
                className="mt-3 rounded-card border border-accent-2/70 p-4"
              >
                <Text>
                  Make <strong>“{a.label}”</strong> eligible for your public profile? Its label and
                  description will be able to appear. Evidence, sources and history never do.
                </Text>
                <div className="mt-4 flex flex-wrap gap-3">
                  <Button
                    disabled={pending}
                    onClick={() =>
                      send(() =>
                        update(a.id, {
                          expected_version: a.version,
                          visibility: "public",
                          confirm_public: true,
                        }),
                      )
                    }
                  >
                    Yes, make “{a.label}” public
                  </Button>
                  <Button variant="secondary" onClick={() => setConfirming(false)}>
                    Keep it private
                  </Button>
                </div>
              </div>
            ) : (
              <div className="mt-3">
                {canBePublic ? (
                  <Button variant="secondary" onClick={() => setConfirming(true)}>
                    Make public…
                  </Button>
                ) : (
                  <Text size="small" tone="muted">
                    {identityCopy.supportHelp[a.support as "source_rejected" | "source_deleted"]}
                  </Text>
                )}
              </div>
            )}
          </section>

          <section aria-labelledby="remove-h">
            <Heading as="h2" size="subheading" id="remove-h">
              Remove
            </Heading>
            <Text size="small" tone="muted" className="mt-1 max-w-xl">
              Removing takes this out of your identity and every public view. You can restore it
              later. It stays in your history.
            </Text>
            <div className="mt-3">
              {confirmingRemove ? (
                <div className="flex flex-wrap gap-3">
                  <Button disabled={pending} onClick={() => send(() => remove(a.id, a.version))}>
                    Yes, remove “{a.label}”
                  </Button>
                  <Button variant="secondary" onClick={() => setConfirmingRemove(false)}>
                    Keep it
                  </Button>
                </div>
              ) : (
                <Button variant="secondary" onClick={() => setConfirmingRemove(true)}>
                  Remove…
                </Button>
              )}
            </div>
          </section>
        </>
      )}
    </div>
  );
}
