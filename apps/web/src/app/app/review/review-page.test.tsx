import { render, screen, within } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { Discovery, ExtractionReview } from "@/lib/api/types";

const state = vi.hoisted(() => ({ review: null as unknown, error: null as unknown }));
vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: vi.fn(), push: vi.fn(), refresh: vi.fn() }),
  notFound: () => {
    throw new Error("NEXT_NOT_FOUND");
  },
  redirect: vi.fn(),
}));
vi.mock("@/lib/api/client", () => {
  class ApiError extends Error {
    constructor(
      readonly code: string,
      message: string,
      readonly status: number,
    ) {
      super(message);
    }
  }
  return {
    ApiError,
    api: {
      getImport: async () => {
        if (state.error) throw state.error;
        return state.review;
      },
      getProviders: async () => [{ id: "claude", label: "Claude", summary: "" }],
    },
  };
});
vi.mock("./[extractionId]/actions", () => ({ decideAction: vi.fn() }));
vi.mock("./actions", () => ({ deleteImportAction: vi.fn() }));

import ReviewPage from "./[extractionId]/page";

const EID = "11111111-2222-4333-8444-555555555555";
const d = (id: string, over: Partial<Discovery> = {}): Discovery => ({
  id,
  attr_id: id,
  category: "interest",
  label: `Label ${id}`,
  value: `Value ${id}`,
  original_label: `Label ${id}`,
  original_value: `Value ${id}`,
  basis: "explicit",
  confidence: 0.5,
  status: "proposed",
  visibility: "private",
  evidence: [{ provider: "claude", kind: "observation", text: "e" }],
  source: {
    provider: "claude",
    extraction_id: EID,
    chunk_index: 1,
    chunk_total: 1,
    imported_at: "2026-01-01T00:00:00Z",
  },
  conflict: false,
  ...over,
});
const status = (over = {}) => ({
  extraction_id: EID, provider: "claude", total: 1, received: [1], missing: [], complete: true, ...over,
}); // prettier-ignore

async function renderPage(review: ExtractionReview) {
  state.review = review;
  render(await ReviewPage({ params: Promise.resolve({ extractionId: EID }) }));
}

beforeEach(() => {
  state.error = null;
});

describe("review page (API faked)", () => {
  it("separates stated, mixed and inferred discoveries and keeps unknowns apart", async () => {
    await renderPage({
      extraction: status(),
      discoveries: [d("a"), d("b", { basis: "mixed" }), d("c", { basis: "inferred" })],
      unknowns: ["Preferred work hours."],
    });
    const stated = screen.getByRole("region", { name: "Stated" });
    expect(within(stated).getByText("Label a")).toBeInTheDocument();
    expect(within(stated).queryByText("Label c")).toBeNull();
    expect(
      within(screen.getByRole("region", { name: "Stated and inferred" })).getByText("Label b"),
    ).toBeInTheDocument();
    expect(
      within(screen.getByRole("region", { name: "Inferred" })).getByText("Label c"),
    ).toBeInTheDocument();
    expect(
      within(screen.getByRole("region", { name: "Unknown or missing" })).getByText(
        "Preferred work hours.",
      ),
    ).toBeInTheDocument();
    expect(screen.queryByText("This reply is incomplete")).toBeNull();
  });

  it("states plainly when the reply is incomplete and links to paste the rest", async () => {
    await renderPage({
      extraction: status({ total: 3, received: [1], missing: [2, 3], complete: false }),
      discoveries: [d("a")],
      unknowns: [],
    });
    expect(screen.getByRole("heading", { name: "This reply is incomplete" })).toBeInTheDocument();
    expect(screen.getByText(/Part 2, 3 of 3 has not been pasted yet/)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Paste the next part" })).toHaveAttribute(
      "href",
      "/app/summon/claude/import",
    );
    expect(screen.getByText(/last part, which has not arrived yet/)).toBeInTheDocument();
  });

  it("shows a conflicts section only when discoveries actually conflict", async () => {
    await renderPage({ extraction: status(), discoveries: [d("a")], unknowns: [] });
    expect(screen.queryByRole("region", { name: "Conflicting statements" })).toBeNull();
    document.body.innerHTML = "";
    await renderPage({
      extraction: status(),
      discoveries: [
        d("x1", { attr_id: "style", conflict: true }),
        d("x2", { attr_id: "style", conflict: true }),
      ],
      unknowns: [],
    });
    const section = screen.getByRole("region", { name: "Conflicting statements" });
    expect(within(section).getAllByRole("heading", { level: 3 })).toHaveLength(2);
    expect(screen.queryByRole("region", { name: "Stated" })).toBeNull();
  });

  it("is honest when nothing was found", async () => {
    await renderPage({ extraction: status(), discoveries: [], unknowns: [] });
    expect(screen.getByText("Nothing to review in this reply")).toBeInTheDocument();
    expect(
      screen.getByText("The assistant did not list anything it could not determine."),
    ).toBeInTheDocument();
  });

  it("is not found for someone else's or unknown imports", async () => {
    const { ApiError } = await import("@/lib/api/client");
    state.error = new ApiError("not_found", "x", 404);
    await expect(ReviewPage({ params: Promise.resolve({ extractionId: EID }) })).rejects.toThrow(
      "NEXT_NOT_FOUND",
    );
    await expect(
      ReviewPage({ params: Promise.resolve({ extractionId: "not-a-uuid" }) }),
    ).rejects.toThrow("NEXT_NOT_FOUND");
  });
});
