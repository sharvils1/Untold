import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { AuthAdapter } from "@/lib/auth/types";

const router = vi.hoisted(() => ({ replace: vi.fn(), push: vi.fn(), refresh: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => router, usePathname: () => "/" }));

import { AuthForm } from "./AuthForm";
import { SignOutButton } from "./SignOutButton";

function fakeAdapter(overrides: Partial<AuthAdapter> = {}): AuthAdapter {
  return {
    signUp: vi.fn().mockResolvedValue({ status: "signed_in" }),
    signInWithPassword: vi.fn().mockResolvedValue({ status: "signed_in" }),
    signOut: vi.fn().mockResolvedValue({ status: "signed_out" }),
    ...overrides,
  };
}

function fill(email: string, password: string) {
  fireEvent.change(screen.getByLabelText("Email"), { target: { value: email } });
  fireEvent.change(screen.getByLabelText("Password"), { target: { value: password } });
}

beforeEach(() => vi.clearAllMocks());

describe("AuthForm (unit test with a fake adapter, not a Supabase call)", () => {
  it("validates before calling the adapter and ties errors to fields", async () => {
    const adapter = fakeAdapter();
    render(<AuthForm mode="sign-up" adapter={adapter} />);
    fill("not-an-email", "short");
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));
    expect(await screen.findByText("Enter a valid email address.")).toBeInTheDocument();
    expect(screen.getByLabelText("Email")).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByText("Use at least 8 characters.")).toBeInTheDocument();
    expect(adapter.signUp).not.toHaveBeenCalled();
  });

  it("signs in and goes to a safe next path", async () => {
    const adapter = fakeAdapter();
    render(<AuthForm mode="sign-in" next="/app/summon" adapter={adapter} />);
    fill("a@b.co", "password1");
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/app/summon"));
    expect(adapter.signInWithPassword).toHaveBeenCalledWith("a@b.co", "password1");
  });

  it("ignores an unsafe next path", async () => {
    render(<AuthForm mode="sign-in" next="https://evil.example" adapter={fakeAdapter()} />);
    fill("a@b.co", "password1");
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/app"));
  });

  it("shows the adapter error and does not navigate", async () => {
    const adapter = fakeAdapter({
      signInWithPassword: vi
        .fn()
        .mockResolvedValue({ status: "error", message: "That email and password do not match." }),
    });
    render(<AuthForm mode="sign-in" adapter={adapter} />);
    fill("a@b.co", "wrong");
    fireEvent.click(screen.getByRole("button", { name: "Sign in" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("do not match");
    expect(router.replace).not.toHaveBeenCalled();
  });

  it("is honest when email confirmation is required: no navigation, says not signed in", async () => {
    const adapter = fakeAdapter({
      signUp: vi.fn().mockResolvedValue({ status: "confirmation_required" }),
    });
    render(<AuthForm mode="sign-up" adapter={adapter} />);
    fill("a@b.co", "password1");
    fireEvent.click(screen.getByRole("button", { name: "Create account" }));
    expect(await screen.findByRole("heading", { name: "Check your email" })).toBeInTheDocument();
    expect(screen.getByText(/not signed in yet/i)).toBeInTheDocument();
    expect(router.replace).not.toHaveBeenCalled();
  });

  it("links to the other mode and preserves next", () => {
    render(<AuthForm mode="sign-in" next="/app/summon" adapter={fakeAdapter()} />);
    expect(screen.getByRole("link", { name: "Create an account" })).toHaveAttribute(
      "href",
      "/sign-up?next=%2Fapp%2Fsummon",
    );
  });
});

describe("SignOutButton", () => {
  it("clears the session through the adapter and returns to the landing page", async () => {
    const adapter = fakeAdapter();
    const assign = vi.fn();
    vi.stubGlobal("location", { assign });
    render(<SignOutButton adapter={adapter} />);
    fireEvent.click(screen.getByRole("button", { name: "Sign out" }));
    await waitFor(() => expect(assign).toHaveBeenCalledWith("/"));
    expect(adapter.signOut).toHaveBeenCalled();
    vi.unstubAllGlobals();
  });

  it("stays put and says so when sign-out fails", async () => {
    const adapter = fakeAdapter({
      signOut: vi.fn().mockResolvedValue({ status: "error", message: "x" }),
    });
    const assign = vi.fn();
    vi.stubGlobal("location", { assign });
    render(<SignOutButton adapter={adapter} />);
    fireEvent.click(screen.getByRole("button", { name: "Sign out" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Sign-out failed");
    expect(assign).not.toHaveBeenCalled();
    vi.unstubAllGlobals();
  });
});
