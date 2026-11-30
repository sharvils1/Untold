import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { PromptCopyBlock } from "./prompt-copy-block";

afterEach(() => vi.unstubAllGlobals());

describe("PromptCopyBlock", () => {
  it("shows the exact text in a labelled read-only region", () => {
    render(<PromptCopyBlock label="Prompt for Claude" text={"line one\nline two"} />);
    const area = screen.getByLabelText("Prompt for Claude") as HTMLTextAreaElement;
    expect(area.readOnly).toBe(true);
    expect(area.value).toBe("line one\nline two");
  });

  it("copies the text and announces success", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    vi.stubGlobal("navigator", { clipboard: { writeText } });
    render(<PromptCopyBlock label="p" text="hello" />);
    fireEvent.click(screen.getByRole("button", { name: "Copy prompt" }));
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("on your clipboard"));
    expect(writeText).toHaveBeenCalledWith("hello");
    expect(screen.getByRole("button", { name: "Copied" })).toBeInTheDocument();
  });

  it("does not claim success when the clipboard is unavailable, and selects the text instead", async () => {
    vi.stubGlobal("navigator", {});
    render(<PromptCopyBlock label="p" text="hello" />);
    fireEvent.click(screen.getByRole("button", { name: "Copy prompt" }));
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("blocked copying"));
    expect(screen.getByRole("button", { name: "Copy prompt" })).toBeInTheDocument();
    expect(document.activeElement).toBe(screen.getByLabelText("p"));
  });

  it("handles a rejected clipboard write", async () => {
    vi.stubGlobal("navigator", {
      clipboard: { writeText: vi.fn().mockRejectedValue(new Error("denied")) },
    });
    render(<PromptCopyBlock label="p" text="hello" />);
    fireEvent.click(screen.getByRole("button", { name: "Copy prompt" }));
    await waitFor(() => expect(screen.getByRole("status")).toHaveTextContent("blocked copying"));
  });
});
