import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { publicFixture } from "@/components/public/fixtures";
import type { CircleDetail, DiscoverItem, Notices, Related } from "@/lib/api/types";

const refresh = vi.hoisted(() => vi.fn());
const push = vi.hoisted(() => vi.fn());
const ok = { ok: true as const };
const actions = vi.hoisted(() => {
  const f = () => vi.fn(async (): Promise<unknown> => ({ ok: true }));
  return {
    followAction: f(),
    unfollowAction: f(),
    connectAction: f(),
    answerConnectionAction: f(),
    endConnectionAction: f(),
    blockAction: f(),
    unblockAction: f(),
    markReadAction: f(),
    createCircleAction: f(),
    updateCircleAction: f(),
    deleteCircleAction: f(),
    joinCircleAction: f(),
    leaveCircleAction: f(),
    answerCircleRequestAction: f(),
    removeCircleMemberAction: f(),
    setCircleRoleAction: f(),
  };
});
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh, push }) }));
vi.mock("@/app/app/social/actions", () => actions);

import { ActionButton } from "./ActionButton";
import { CircleForm } from "./CircleForm";
import { CircleView } from "./CircleView";
import { DiscoverCard } from "./DiscoverCard";
import { NoticeList } from "./NoticeList";
import { PeopleSection } from "./PeopleSection";

const item = (over: Partial<DiscoverItem> = {}): DiscoverItem => ({
  handle: "bea",
  display_name: "Bea",
  has_avatar: true,
  introduction: "I map things.",
  cards: publicFixture().cards,
  shared_attributes: [{ category: "interest", label: "Folklore" }],
  shared_interests: [],
  reasons: ["You both: Folklore (interest)"],
  shared_count: 1,
  following: false,
  connection: { state: "none", id: null },
  ...over,
});

beforeEach(() => {
  vi.clearAllMocks();
  for (const a of Object.values(actions)) a.mockImplementation(async () => ok);
});

describe("ActionButton", () => {
  it("runs the action, then refreshes the page data", async () => {
    const action = vi.fn(async () => ok);
    render(<ActionButton label="Do it" action={action} />);
    await userEvent.click(screen.getByRole("button", { name: "Do it" }));
    await waitFor(() => expect(refresh).toHaveBeenCalled());
    expect(action).toHaveBeenCalledTimes(1);
  });

  it("shows the failure beside the button and does not refresh", async () => {
    const action = vi.fn(async () => ({ ok: false as const, code: "x", message: "Not found." }));
    render(<ActionButton label="Do it" action={action} />);
    await userEvent.click(screen.getByRole("button", { name: "Do it" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Not found.");
    expect(refresh).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Do it" })).toBeEnabled();
  });

  it("asks first when destructive, and cancelling does nothing", async () => {
    const action = vi.fn(async () => ok);
    render(
      <ActionButton
        label="Remove"
        confirm="Really remove?"
        confirmLabel="Yes, remove"
        action={action}
      />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Remove" }));
    expect(action).not.toHaveBeenCalled();
    expect(screen.getByRole("group", { name: "Really remove?" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(action).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "Remove" }));
    await userEvent.click(screen.getByRole("button", { name: "Yes, remove" }));
    await waitFor(() => expect(action).toHaveBeenCalledTimes(1));
  });

  it("sends a signed-out user to sign in", async () => {
    const action = vi.fn(async () => ({
      ok: false as const,
      code: "unauthenticated",
      message: "x",
    }));
    render(<ActionButton label="Go" action={action} />);
    await userEvent.click(screen.getByRole("button", { name: "Go" }));
    await waitFor(() => expect(push).toHaveBeenCalledWith("/sign-in"));
  });
});

describe("DiscoverCard", () => {
  it("shows the public face, why it appears and a link to the page", () => {
    render(
      <ul>
        <DiscoverCard item={item()} canAct />
      </ul>,
    );
    expect(screen.getByRole("link", { name: /View page of Bea/ })).toHaveAttribute(
      "href",
      "/u/bea",
    );
    expect(screen.getByRole("img", { name: "Portrait of Bea" })).toHaveAttribute(
      "src",
      "/u/bea/avatar",
    );
    const why = screen.getByRole("list", { name: "Why Bea appears" });
    expect(within(why).getByText("You both: Folklore (interest)")).toBeInTheDocument();
    expect(screen.getByText(/I map things/)).toBeInTheDocument();
    expect(document.querySelector("svg[role=img]")).not.toBeNull(); // the chosen card
  });

  it("offers follow, connect and block, and sends the handle only", async () => {
    render(
      <ul>
        <DiscoverCard item={item()} canAct />
      </ul>,
    );
    await userEvent.click(screen.getByRole("button", { name: "Follow" }));
    await userEvent.click(screen.getByRole("button", { name: "Connect" }));
    expect(actions.followAction).toHaveBeenCalledWith("bea");
    expect(actions.connectAction).toHaveBeenCalledWith("bea");
    await userEvent.click(screen.getByRole("button", { name: "Block" }));
    expect(actions.blockAction).not.toHaveBeenCalled(); // asks first
    expect(screen.getByRole("group")).toHaveTextContent(/They are not told/);
    await userEvent.click(screen.getByRole("button", { name: "Yes, block Bea" }));
    await waitFor(() => expect(actions.blockAction).toHaveBeenCalledWith("bea"));
  });

  it("renders no actions without your own published page", () => {
    render(
      <ul>
        <DiscoverCard item={item()} canAct={false} />
      </ul>,
    );
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.getByRole("link", { name: /View page/ })).toBeInTheDocument();
  });

  it("follows the relation state", async () => {
    const { rerender } = render(
      <ul>
        <DiscoverCard
          item={item({ following: true, connection: { state: "pending_in", id: "c1" } })}
          canAct
        />
      </ul>,
    );
    expect(screen.queryByRole("button", { name: "Follow" })).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Accept" }));
    expect(actions.answerConnectionAction).toHaveBeenCalledWith("c1", true);
    rerender(
      <ul>
        <DiscoverCard item={item({ connection: { state: "pending_out", id: "c2" } })} canAct />
      </ul>,
    );
    await userEvent.click(screen.getByRole("button", { name: "Cancel request" }));
    expect(actions.endConnectionAction).toHaveBeenCalledWith("c2");
    rerender(
      <ul>
        <DiscoverCard item={item({ connection: { state: "connected", id: "c3" } })} canAct />
      </ul>,
    );
    expect(screen.getByText("Connected")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Connect" })).toBeNull();
  });

  it("is honest when nothing is shared and has no messaging or feed controls", () => {
    render(
      <ul>
        <DiscoverCard
          item={item({ reasons: ["Recently published"], shared_count: 0, cards: [] })}
          canAct
        />
      </ul>,
    );
    expect(screen.getByText("Recently published")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /message|chat|comment|like/i })).toBeNull();
  });
});

describe("PeopleSection", () => {
  const person = { handle: "bea", display_name: null, has_avatar: false };
  const rel = (over: Partial<Related> = {}): Related => ({
    id: "r1",
    since: "2026-10-01T00:00:00Z",
    person,
    ...over,
  });

  it("says so when a list is empty", () => {
    render(<PeopleSection kind="following" items={[]} />);
    expect(screen.getByRole("heading", { name: "Following" })).toBeInTheDocument();
    expect(screen.getByText("You are not following anyone yet.")).toBeInTheDocument();
  });

  it("answers requests and removes connections after asking", async () => {
    const { rerender } = render(<PeopleSection kind="requests_in" items={[rel()]} />);
    await userEvent.click(screen.getByRole("button", { name: "Decline" }));
    expect(actions.answerConnectionAction).toHaveBeenCalledWith("r1", false);
    rerender(<PeopleSection kind="connections" items={[rel()]} />);
    await userEvent.click(screen.getByRole("button", { name: "Remove connection" }));
    expect(actions.endConnectionAction).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "Yes, remove" }));
    await waitFor(() => expect(actions.endConnectionAction).toHaveBeenCalledWith("r1"));
  });

  it("shows a neutral entry for a blocked person who took their page down, still removable", async () => {
    render(<PeopleSection kind="blocked" items={[rel({ person: null })]} />);
    expect(screen.getByText("Someone who took their page down")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Unblock" }));
    expect(actions.unblockAction).toHaveBeenCalledWith("r1");
  });
});

describe("NoticeList", () => {
  const notices = (over: Partial<Notices> = {}): Notices => ({
    unread: 1,
    items: [
      {
        id: "n1",
        kind: "connection_request",
        created_at: "2026-10-01T10:00:00Z",
        read: false,
        actor: { handle: "bea", display_name: "Bea", has_avatar: false },
        circle: null,
      },
      {
        id: "n2",
        kind: "circle_join_request",
        created_at: "2026-10-01T09:00:00Z",
        read: true,
        actor: { handle: "cy", display_name: null, has_avatar: false },
        circle: { id: "c1", name: "Night readers" },
      },
    ],
    ...over,
  });

  it("names the actor by public name and links where it makes sense", () => {
    render(<NoticeList notices={notices()} />);
    expect(screen.getByRole("link", { name: /Bea wants to connect/ })).toHaveAttribute(
      "href",
      "/u/bea",
    );
    expect(screen.getByRole("link", { name: "@cy asked to join Night readers" })).toHaveAttribute(
      "href",
      "/app/circles/c1",
    );
    expect(screen.getByText("1 new")).toBeInTheDocument();
  });

  it("marks everything as read, and hides the button when there is nothing new", async () => {
    const { rerender } = render(<NoticeList notices={notices()} />);
    await userEvent.click(screen.getByRole("button", { name: "Mark all as read" }));
    expect(actions.markReadAction).toHaveBeenCalled();
    rerender(<NoticeList notices={notices({ unread: 0, items: [] })} />);
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.getByText("Nothing new.")).toBeInTheDocument();
  });
});

const circle = (over: Partial<CircleDetail> = {}): CircleDetail => ({
  id: "c1",
  name: "Night readers",
  description: "We read at night.",
  visibility: "public",
  created_at: "2026-10-01T00:00:00Z",
  member_count: 2,
  my_role: null,
  my_state: "none",
  members: [
    {
      member_id: null,
      role: "owner",
      joined_at: "2026-10-01T00:00:00Z",
      person: { handle: "alice", display_name: "Alice", has_avatar: false },
    },
    { member_id: null, role: "member", joined_at: "2026-10-02T00:00:00Z", person: null },
  ],
  requests: null,
  ...over,
});

describe("CircleView", () => {
  it("lets a stranger join a public Circle, saying their handle will be listed", async () => {
    render(<CircleView circle={circle()} canAct />);
    await userEvent.click(
      screen.getByRole("button", { name: "Join. Your handle will be listed." }),
    );
    expect(actions.joinCircleAction).toHaveBeenCalledWith("c1");
    expect(screen.getByText("Someone who took their page down")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Remove|Delete|Approve/ })).toBeNull();
  });

  it("hides the member list of a private Circle from a non-member and asks instead of joining", async () => {
    render(
      <CircleView
        circle={circle({ visibility: "private", members: null, member_count: null })}
        canAct
      />,
    );
    expect(screen.getByText("The member list is for members only.")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Ask to join" }));
    expect(actions.joinCircleAction).toHaveBeenCalled();
  });

  it("does not offer joining without a published page", () => {
    render(<CircleView circle={circle()} canAct={false} />);
    expect(screen.queryByRole("button", { name: /Join/ })).toBeNull();
    expect(screen.getByText(/publish your page first/i)).toBeInTheDocument();
  });

  it("lets a requester withdraw", async () => {
    render(<CircleView circle={circle({ my_state: "requested" })} canAct />);
    expect(screen.getByRole("status")).toHaveTextContent(/Request sent/);
    await userEvent.click(screen.getByRole("button", { name: "Withdraw request" }));
    expect(actions.leaveCircleAction).toHaveBeenCalledWith("c1");
  });

  it("gives a member only leave, after asking", async () => {
    render(<CircleView circle={circle({ my_role: "member", my_state: "member" })} canAct />);
    expect(screen.queryByRole("button", { name: /Remove|Delete|Approve|Edit/ })).toBeNull();
    await userEvent.click(screen.getByRole("button", { name: "Leave" }));
    expect(actions.leaveCircleAction).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "Yes, leave" }));
    await waitFor(() => expect(actions.leaveCircleAction).toHaveBeenCalledWith("c1"));
  });

  const mine = (role: "owner" | "moderator") =>
    circle({
      my_role: role,
      my_state: "member",
      requests: [
        {
          id: "q1",
          since: "2026-10-03T00:00:00Z",
          person: { handle: "cy", display_name: null, has_avatar: false },
        },
      ],
      members: [
        {
          member_id: "m0",
          role: "owner",
          joined_at: "2026-10-01T00:00:00Z",
          person: { handle: "alice", display_name: "Alice", has_avatar: false },
        },
        {
          member_id: "m1",
          role: "moderator",
          joined_at: "2026-10-02T00:00:00Z",
          person: { handle: "bea", display_name: "Bea", has_avatar: false },
        },
        {
          member_id: "m2",
          role: "member",
          joined_at: "2026-10-02T00:00:00Z",
          person: { handle: "dee", display_name: "Dee", has_avatar: false },
        },
      ],
    });

  it("lets a moderator answer requests and remove plain members only", async () => {
    render(<CircleView circle={mine("moderator")} canAct />);
    await userEvent.click(screen.getByRole("button", { name: "Approve" }));
    expect(actions.answerCircleRequestAction).toHaveBeenCalledWith("q1", true);
    expect(screen.getAllByRole("button", { name: "Remove" })).toHaveLength(1); // not the owner, not a moderator
    expect(screen.queryByRole("button", { name: /Make moderator|Make member/ })).toBeNull();
    expect(screen.queryByRole("button", { name: "Delete Circle" })).toBeNull();
    expect(screen.queryByRole("form", { name: "Save" })).toBeNull();
  });

  it("lets the owner edit, appoint, ban and delete, each destructive step confirmed", async () => {
    render(<CircleView circle={mine("owner")} canAct />);
    expect(screen.getByRole("form", { name: "Save" })).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Make moderator" }));
    expect(actions.setCircleRoleAction).toHaveBeenCalledWith("m2", "moderator");
    await userEvent.click(screen.getByRole("button", { name: "Make member" }));
    expect(actions.setCircleRoleAction).toHaveBeenCalledWith("m1", "member");
    await userEvent.click(screen.getAllByRole("button", { name: "Remove and ban" })[0]!);
    expect(actions.removeCircleMemberAction).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "Yes, remove and ban" }));
    await waitFor(() => expect(actions.removeCircleMemberAction).toHaveBeenCalledWith("m1", true));
    await userEvent.click(screen.getByRole("button", { name: "Delete Circle" }));
    expect(actions.deleteCircleAction).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "Yes, delete it" }));
    await waitFor(() => expect(actions.deleteCircleAction).toHaveBeenCalledWith("c1"));
    await waitFor(() => expect(push).toHaveBeenCalledWith("/app/circles"));
  });
});

describe("CircleForm", () => {
  it("cannot be submitted without a name and sends trimmed values", async () => {
    const action = vi.fn(async (body: unknown) => ({
      ok: true as const,
      id: "new1",
      echoed: body,
    }));
    render(<CircleForm action={action} submitLabel="Create Circle" goTo />);
    const submit = screen.getByRole("button", { name: "Create Circle" });
    expect(submit).toBeDisabled();
    await userEvent.type(screen.getByLabelText("Name"), "  Night readers ");
    await userEvent.click(screen.getByRole("radio", { name: /Private/ }));
    await userEvent.click(submit);
    await waitFor(() =>
      expect(action).toHaveBeenCalledWith({
        name: "Night readers",
        description: null,
        visibility: "private",
      }),
    );
    await waitFor(() => expect(push).toHaveBeenCalledWith("/app/circles/new1"));
  });

  it("shows the API's reason and keeps what was typed", async () => {
    const action = vi.fn(async () => ({
      ok: false as const,
      code: "sensitive_category",
      message: "Not supported topic.",
    }));
    render(<CircleForm action={action} submitLabel="Create Circle" />);
    await userEvent.type(screen.getByLabelText("Name"), "Some name");
    await userEvent.click(screen.getByRole("button", { name: "Create Circle" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Not supported topic.");
    expect(screen.getByLabelText("Name")).toHaveValue("Some name");
    expect(screen.getByText(/health, sexuality, religion/)).toBeInTheDocument();
  });
});
