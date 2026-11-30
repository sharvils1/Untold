import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const router = vi.hoisted(() => ({ replace: vi.fn(), push: vi.fn(), refresh: vi.fn() }));
vi.mock("next/navigation", () => ({
  useRouter: () => router,
  usePathname: () => "/app/onboarding",
}));

import { OnboardingExperience, type SaveResult } from "./OnboardingExperience";

const catalog = [
  { id: "music", label: "Music" },
  { id: "art", label: "Art" },
  { id: "games", label: "Games" },
];
const empty = { displayName: "", introduction: "", interests: [] as string[] };

function setup(
  save = vi.fn<(...a: unknown[]) => Promise<SaveResult>>().mockResolvedValue({ ok: true }),
  firstTime = true,
  initial = empty,
) {
  render(
    <OnboardingExperience
      initial={initial}
      catalog={catalog}
      firstTime={firstTime}
      save={save as never}
    />,
  );
  return save;
}
const next = () => fireEvent.click(screen.getByRole("button", { name: "Continue" }));

beforeEach(() => vi.clearAllMocks());

describe("OnboardingExperience", () => {
  it("requires a display name before continuing", () => {
    setup();
    next();
    expect(screen.getByText("Tell the mirror what to call you.")).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(
      "What shall the mirror call you?",
    );
  });

  it("walks name, introduction, interests and review, then saves exactly what was entered", async () => {
    const save = setup();
    fireEvent.change(screen.getByLabelText("Display name"), { target: { value: "  Ada " } });
    next();
    fireEvent.change(screen.getByLabelText(/short introduction/i), { target: { value: "Maker." } });
    next();
    fireEvent.click(screen.getByRole("button", { name: "Music" }));
    fireEvent.click(screen.getByRole("button", { name: "Art" }));
    expect(screen.getByRole("button", { name: "Music" })).toHaveAttribute("aria-pressed", "true");
    next();
    expect(screen.getByText("Interests", { selector: "dt" }).nextElementSibling).toHaveTextContent(
      "Music, Art",
    );
    expect(screen.getByText(/only you can see this/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Save and continue" }));
    await waitFor(() => expect(router.push).toHaveBeenCalledWith("/app/summon"));
    expect(save).toHaveBeenCalledWith({
      display_name: "Ada",
      introduction: "Maker.",
      interests: ["music", "art"],
    });
    expect(JSON.stringify(save.mock.calls[0])).not.toMatch(/user_id/);
  });

  it("sends a blank introduction as null and returns to /app when editing", async () => {
    const save = setup(undefined, false, { displayName: "Ada", introduction: "", interests: [] });
    next();
    next();
    next();
    fireEvent.click(screen.getByRole("button", { name: "Save and continue" }));
    await waitFor(() => expect(router.push).toHaveBeenCalledWith("/app"));
    expect(save).toHaveBeenCalledWith({ display_name: "Ada", introduction: null, interests: [] });
  });

  it("keeps the answers and explains when saving fails", async () => {
    const save = vi.fn().mockResolvedValue({
      ok: false,
      code: "unavailable",
      message: "The mirror cannot be reached right now.",
    });
    setup(save, true, { displayName: "Ada", introduction: "", interests: ["music"] });
    next();
    next();
    next();
    fireEvent.click(screen.getByRole("button", { name: "Save and continue" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("cannot be reached");
    expect(router.push).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Save and continue" })).toBeEnabled();
    expect(screen.getByText("Interests", { selector: "dt" }).nextElementSibling).toHaveTextContent(
      "Music",
    );
  });

  it("sends the user to sign-in when the session has ended", async () => {
    setup(vi.fn().mockResolvedValue({ ok: false, code: "unauthenticated", message: "" }), true, {
      displayName: "Ada",
      introduction: "",
      interests: [],
    });
    next();
    next();
    next();
    fireEvent.click(screen.getByRole("button", { name: "Save and continue" }));
    await waitFor(() =>
      expect(router.replace).toHaveBeenCalledWith("/sign-in?next=/app/onboarding"),
    );
  });

  it("limits interests to 12 and disables the rest", () => {
    const many = Array.from({ length: 14 }, (_, i) => ({ id: `i${i}`, label: `Interest ${i}` }));
    render(<OnboardingExperience initial={empty} catalog={many} firstTime save={vi.fn()} />);
    fireEvent.change(screen.getByLabelText("Display name"), { target: { value: "Ada" } });
    next();
    next();
    many
      .slice(0, 12)
      .forEach((i) => fireEvent.click(screen.getByRole("button", { name: i.label })));
    expect(screen.getByRole("button", { name: "Interest 12" })).toBeDisabled();
    expect(screen.getByText(/12 of 12 chosen/)).toBeInTheDocument();
  });

  it("marks the current step for assistive technology", () => {
    setup();
    const current = within(screen.getByRole("list", { name: "Progress" }))
      .getAllByRole("listitem")
      .filter((li) => li.getAttribute("aria-current") === "step");
    expect(current).toHaveLength(1);
    expect(current[0]).toHaveTextContent("Step 1 of 4");
  });
});
