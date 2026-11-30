"use client";

import { Button, Card, Heading, Input, Stack, Text } from "@untold/ui";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { createBrowserAuthAdapter } from "@/lib/supabase/browser";
import { MIN_PASSWORD_LENGTH, safeNextPath, type AuthAdapter } from "@/lib/auth/types";
import { authCopy } from "@/copy/haunted";

export interface AuthFormProps {
  mode: "sign-in" | "sign-up";
  next?: string | null;
  /** Injected in tests. In the app the Supabase browser adapter is created on submit. */
  adapter?: AuthAdapter;
}

const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function AuthForm({ mode, next, adapter }: AuthFormProps) {
  const router = useRouter();
  const copy = authCopy[mode];
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState<{ email?: string; password?: string }>({});
  const [formError, setFormError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const [confirmationSentTo, setConfirmationSentTo] = useState<string | null>(null);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    const nextErrors: typeof errors = {};
    if (!EMAIL.test(email.trim())) nextErrors.email = "Enter a valid email address.";
    if (mode === "sign-up" && password.length < MIN_PASSWORD_LENGTH) {
      nextErrors.password = `Use at least ${MIN_PASSWORD_LENGTH} characters.`;
    }
    if (mode === "sign-in" && !password) nextErrors.password = "Enter your password.";
    setErrors(nextErrors);
    setFormError(null);
    if (nextErrors.email || nextErrors.password) return;

    setPending(true);
    try {
      let auth: AuthAdapter;
      try {
        auth = adapter ?? createBrowserAuthAdapter();
      } catch {
        setFormError("Sign-in is not configured on this deployment.");
        return;
      }
      const address = email.trim();
      const result =
        mode === "sign-up"
          ? await auth.signUp(address, password)
          : await auth.signInWithPassword(address, password);
      if (result.status === "error") {
        setFormError(result.message);
      } else if (result.status === "confirmation_required") {
        setConfirmationSentTo(address);
      } else {
        router.replace(safeNextPath(next));
        router.refresh();
      }
    } finally {
      setPending(false);
    }
  }

  if (confirmationSentTo) {
    return (
      <Card tone="raised" role="status" className="untold-rise">
        <Stack gap="md">
          <Heading as="h1" size="heading">
            {authCopy.confirmation.title}
          </Heading>
          <Text tone="muted">
            We sent a confirmation link to{" "}
            <strong className="text-text">{confirmationSentTo}</strong>.{" "}
            {authCopy.confirmation.text}
          </Text>
          <Text size="small" tone="muted">
            You are not signed in yet.{" "}
            <Link href="/sign-in" className="text-accent underline underline-offset-4">
              Go to sign in
            </Link>
          </Text>
        </Stack>
      </Card>
    );
  }

  const otherHref = mode === "sign-in" ? "/sign-up" : "/sign-in";
  const otherWithNext = next ? `${otherHref}?next=${encodeURIComponent(next)}` : otherHref;

  return (
    <Card tone="raised" className="untold-rise">
      <form onSubmit={onSubmit} noValidate aria-labelledby="auth-title">
        <Stack gap="lg">
          <Stack gap="sm">
            <Heading as="h1" size="heading" id="auth-title">
              {copy.title}
            </Heading>
            <Text tone="muted">{copy.lead}</Text>
          </Stack>
          {formError ? (
            <p
              role="alert"
              className="rounded-card border border-danger/60 p-3 text-sm text-danger"
            >
              {formError}
            </p>
          ) : null}
          <Input
            label="Email"
            type="email"
            name="email"
            autoComplete="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            error={errors.email}
          />
          <Input
            label="Password"
            type="password"
            name="password"
            autoComplete={mode === "sign-up" ? "new-password" : "current-password"}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            hint={mode === "sign-up" ? `At least ${MIN_PASSWORD_LENGTH} characters.` : undefined}
            error={errors.password}
          />
          <Button type="submit" size="lg" disabled={pending} aria-busy={pending}>
            {pending ? copy.pending : copy.submit}
          </Button>
          <Text size="small" tone="muted">
            {copy.switchPrompt}{" "}
            <Link href={otherWithNext} className="text-accent underline underline-offset-4">
              {copy.switchAction}
            </Link>
          </Text>
        </Stack>
      </form>
    </Card>
  );
}
