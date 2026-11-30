"use client";

import { Button } from "@untold/ui";
import { useState } from "react";
import { createBrowserAuthAdapter } from "@/lib/supabase/browser";
import type { AuthAdapter } from "@/lib/auth/types";

export function SignOutButton({ adapter }: { adapter?: AuthAdapter }) {
  const [pending, setPending] = useState(false);
  const [failed, setFailed] = useState(false);

  async function signOut() {
    setPending(true);
    setFailed(false);
    try {
      const result = await (adapter ?? createBrowserAuthAdapter()).signOut();
      if (result.status === "signed_out") {
        // A full navigation guarantees the layout, nav and every cached page forget the session.
        // eslint-disable-next-line @next/next/no-location-assign-relative-destination -- deliberate hard navigation
        window.location.assign("/");
        return;
      }
      setFailed(true);
    } catch {
      setFailed(true);
    } finally {
      setPending(false);
    }
  }

  return (
    <>
      <Button variant="secondary" onClick={signOut} disabled={pending}>
        {pending ? "Signing out" : "Sign out"}
      </Button>
      {failed ? (
        <span role="alert" className="text-sm text-danger">
          Sign-out failed. Try again.
        </span>
      ) : null}
    </>
  );
}
