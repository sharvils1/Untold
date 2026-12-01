import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { DELETE_PHRASE, DeleteAccount } from "./DeleteAccount";

vi.mock("@untold/ui", async () => {
  const React = await import("react");
  return {
    Button: (p: React.ButtonHTMLAttributes<HTMLButtonElement>) => React.createElement("button", p),
    Text: (p: { children: React.ReactNode }) => React.createElement("p", null, p.children),
  };
});

describe("DeleteAccount", () => {
  it("shows nothing destructive until asked, and needs the exact phrase", async () => {
    const remove = vi.fn().mockResolvedValue({ ok: false, code: "error", message: "No." });
    render(<DeleteAccount remove={remove} />);
    expect(screen.queryByLabelText(/Type/)).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /Delete my account/ }));
    const submit = screen.getByRole("button", { name: "Delete my account permanently" });
    expect(submit).toBeDisabled();
    fireEvent.change(screen.getByLabelText(/Type/), { target: { value: "delete my account" } });
    expect(submit).toBeDisabled();
    expect(remove).not.toHaveBeenCalled();
  });

  it("sends the phrase and shows a failure without navigating", async () => {
    const remove = vi.fn().mockResolvedValue({ ok: false, code: "error", message: "Try again." });
    render(<DeleteAccount remove={remove} />);
    fireEvent.click(screen.getByRole("button", { name: /Delete my account/ }));
    fireEvent.change(screen.getByLabelText(/Type/), { target: { value: DELETE_PHRASE } });
    fireEvent.click(screen.getByRole("button", { name: "Delete my account permanently" }));
    await waitFor(() => expect(screen.getByRole("alert")).toHaveTextContent("Try again."));
    expect(remove).toHaveBeenCalledWith(DELETE_PHRASE);
  });

  it("can be cancelled", () => {
    render(<DeleteAccount remove={vi.fn()} />);
    fireEvent.click(screen.getByRole("button", { name: /Delete my account/ }));
    fireEvent.click(screen.getByRole("button", { name: "Keep my account" }));
    expect(screen.queryByLabelText(/Type/)).toBeNull();
  });
});
