import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { DeleteActionResult } from "@/lib/extraction/types";

const router = vi.hoisted(() => ({ replace: vi.fn(), push: vi.fn(), refresh: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => router }));

import { DeleteImport } from "./DeleteImport";

const EID = "11111111-2222-4333-8444-555555555555";

function setup(result: DeleteActionResult | Error, afterDeleteHref?: string) {
  const remove = vi.fn(async () => {
    if (result instanceof Error) throw result;
    return result;
  });
  render(
    <DeleteImport
      extractionId={EID}
      providerLabel="Claude"
      remove={remove}
      afterDeleteHref={afterDeleteHref}
    />,
  );
  return remove;
}

beforeEach(() => {
  router.replace.mockClear();
  router.refresh.mockClear();
});

describe("DeleteImport", () => {
  it("asks first, says what is lost, and deletes nothing until confirmed", () => {
    const remove = setup({ ok: true });
    fireEvent.click(screen.getByRole("button", { name: "Delete this import" }));
    expect(screen.getByText(/permanently deletes this Claude import/)).toBeInTheDocument();
    expect(screen.getByText(/confirmations, edits and rejections/)).toBeInTheDocument();
    expect(remove).not.toHaveBeenCalled();
  });

  it("cancelling keeps the import and returns focus to the opening button", async () => {
    const remove = setup({ ok: true });
    fireEvent.click(screen.getByRole("button", { name: "Delete this import" }));
    fireEvent.click(screen.getByRole("button", { name: "Keep it" }));
    expect(remove).not.toHaveBeenCalled();
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Delete this import" })).toHaveFocus(),
    );
  });

  it("Escape cancels", () => {
    const remove = setup({ ok: true });
    fireEvent.click(screen.getByRole("button", { name: "Delete this import" }));
    fireEvent.keyDown(screen.getByRole("group"), { key: "Escape" });
    expect(screen.getByRole("button", { name: "Delete this import" })).toBeInTheDocument();
    expect(remove).not.toHaveBeenCalled();
  });

  it("confirming deletes by id and refreshes the list", async () => {
    const remove = setup({ ok: true });
    fireEvent.click(screen.getByRole("button", { name: "Delete this import" }));
    fireEvent.click(screen.getByRole("button", { name: "Delete permanently" }));
    await waitFor(() => expect(remove).toHaveBeenCalledWith(EID));
    await waitFor(() => expect(router.refresh).toHaveBeenCalled());
  });

  it("navigates away after deleting from the detail page", async () => {
    setup({ ok: true }, "/app/review");
    fireEvent.click(screen.getByRole("button", { name: "Delete this import" }));
    fireEvent.click(screen.getByRole("button", { name: "Delete permanently" }));
    await waitFor(() => expect(router.replace).toHaveBeenCalledWith("/app/review"));
  });

  it("treats an already-deleted import as done", async () => {
    setup({ ok: false, code: "not_found", message: "gone" });
    fireEvent.click(screen.getByRole("button", { name: "Delete this import" }));
    fireEvent.click(screen.getByRole("button", { name: "Delete permanently" }));
    await waitFor(() => expect(router.refresh).toHaveBeenCalled());
  });

  it("shows an error and keeps the choice when deletion fails", async () => {
    setup({ ok: false, code: "unavailable", message: "The mirror cannot be reached." });
    fireEvent.click(screen.getByRole("button", { name: "Delete this import" }));
    fireEvent.click(screen.getByRole("button", { name: "Delete permanently" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("cannot be reached");
    expect(router.refresh).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Delete permanently" })).toBeEnabled();
  });

  it("reports a thrown network failure without claiming success", async () => {
    setup(new Error("boom"));
    fireEvent.click(screen.getByRole("button", { name: "Delete this import" }));
    fireEvent.click(screen.getByRole("button", { name: "Delete permanently" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Nothing was deleted");
  });
});
