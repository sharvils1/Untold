import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import type { DiscoverItem, PublishState } from "@/lib/api/types";

const state = vi.hoisted(() => ({
  items: [] as unknown[],
  published: true,
  circle: null as unknown,
  notFound: false,
}));

vi.mock("next/navigation", () => ({
  useRouter: () => ({ refresh: vi.fn(), push: vi.fn() }),
  redirect: vi.fn(),
  notFound: () => {
    throw new Error("NEXT_NOT_FOUND");
  },
}));
vi.mock("./actions", () => ({
  followAction: vi.fn(),
  unfollowAction: vi.fn(),
  connectAction: vi.fn(),
  answerConnectionAction: vi.fn(),
  endConnectionAction: vi.fn(),
  blockAction: vi.fn(),
  unblockAction: vi.fn(),
  markReadAction: vi.fn(),
  createCircleAction: vi.fn(),
  updateCircleAction: vi.fn(),
  deleteCircleAction: vi.fn(),
  joinCircleAction: vi.fn(),
  leaveCircleAction: vi.fn(),
  answerCircleRequestAction: vi.fn(),
  removeCircleMemberAction: vi.fn(),
  setCircleRoleAction: vi.fn(),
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
  const publishState = () =>
    ({ published: state.published, handle: state.published ? "alice" : null }) as PublishState;
  return {
    ApiError,
    api: {
      discover: async () => state.items,
      getPublishState: async () => publishState(),
      notifications: async () => ({ unread: 0, items: [] }),
      people: async () => [],
      myCircles: async () => ({ member: [], requested: [] }),
      discoverCircles: async () => [],
      getCircle: async () => {
        if (state.notFound) throw new ApiError("not_found", "Not found.", 404);
        return state.circle;
      },
    },
  };
});

import CirclePage from "../circles/[circleId]/page";
import CirclesPage from "../circles/page";
import DiscoverPage from "../discover/page";
import PeoplePage from "../people/page";

const item = (over: Partial<DiscoverItem> = {}): DiscoverItem => ({
  handle: "bea",
  display_name: "Bea",
  has_avatar: false,
  introduction: null,
  cards: [],
  shared_attributes: [],
  shared_interests: [],
  reasons: ["Recently published"],
  shared_count: 0,
  following: false,
  connection: { state: "none", id: null },
  ...over,
});

beforeEach(() => {
  state.items = [];
  state.published = true;
  state.notFound = false;
});

describe("Discover page", () => {
  it("has an honest empty state", async () => {
    render(await DiscoverPage());
    expect(screen.getByRole("heading", { level: 1, name: "Discover" })).toBeInTheDocument();
    expect(screen.getByText("No one else has published yet")).toBeInTheDocument();
  });

  it("lists people, tells how to get better matches, and asks to publish first when needed", async () => {
    state.items = [item()];
    state.published = false;
    render(await DiscoverPage());
    expect(screen.getByRole("list", { name: "People you may want to meet" })).toBeInTheDocument();
    expect(screen.getByText(/making a few statements public/i)).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Publish your page" })).toHaveAttribute(
      "href",
      "/app/publish",
    );
    expect(screen.queryByRole("button", { name: "Follow" })).toBeNull();
  });

  it("hides the matching tip once something is shared, and shows actions when published", async () => {
    state.items = [item({ shared_count: 1, reasons: ["You both: Folklore (interest)"] })];
    render(await DiscoverPage());
    expect(screen.queryByText(/making a few statements public/i)).toBeNull();
    expect(screen.getByRole("button", { name: "Follow" })).toBeInTheDocument();
  });

  it("offers no messaging, feed or score", async () => {
    state.items = [item()];
    render(await DiscoverPage());
    expect(screen.queryByRole("button", { name: /message|chat|comment|like|feed/i })).toBeNull();
    expect(screen.queryByText(/compatib|match %|\\d+%/i)).toBeNull();
  });
});

describe("People and Circles pages", () => {
  it("shows every list with its empty message", async () => {
    render(await PeoplePage());
    for (const h of [
      "Wants to connect with you",
      "Requests you sent",
      "Connections",
      "Following",
      "Followers",
      "Blocked",
    ]) {
      expect(screen.getByRole("heading", { name: h })).toBeInTheDocument();
    }
    expect(screen.getByText("No requests waiting.")).toBeInTheDocument();
    expect(screen.getByText("Nothing new.")).toBeInTheDocument();
  });

  it("asks you to publish before starting a Circle", async () => {
    state.published = false;
    render(await CirclesPage());
    expect(screen.getByText("You are not in a Circle yet.")).toBeInTheDocument();
    expect(screen.getByText("No public Circles yet. Start one.")).toBeInTheDocument();
    expect(screen.getByText(/publish your page first/i)).toBeInTheDocument();
    expect(screen.queryByRole("form")).toBeNull();
  });

  it("offers the create form once published", async () => {
    render(await CirclesPage());
    expect(screen.getByRole("form", { name: "Create Circle" })).toBeInTheDocument();
  });

  it("gives an unknown or hidden Circle the plain not-found page", async () => {
    state.notFound = true;
    const id = "11111111-1111-4111-8111-111111111111";
    await expect(CirclePage({ params: Promise.resolve({ circleId: id }) })).rejects.toThrow(
      "NEXT_NOT_FOUND",
    );
    await expect(CirclePage({ params: Promise.resolve({ circleId: "nope" }) })).rejects.toThrow(
      "NEXT_NOT_FOUND",
    );
  });
});
