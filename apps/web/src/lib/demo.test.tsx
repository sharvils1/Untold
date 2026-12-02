import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { PublicProfileView } from "@/components/public/PublicProfileView";
import { publicFixture } from "@/components/public/fixtures";
import { DEMO_HANDLES, demoCopy, isDemoPerson, readDemoFlags } from "./demo";

const ON = { seeded: true, placeholderAvatars: true };
const OFF = { seeded: false, placeholderAvatars: false };

describe("demo labels", () => {
  it("are off unless the deployment sets exactly 1", () => {
    expect(readDemoFlags({})).toEqual(OFF);
    expect(readDemoFlags({ NEXT_PUBLIC_DEMO_SEEDED: "true" })).toEqual(OFF);
    expect(
      readDemoFlags({ NEXT_PUBLIC_DEMO_SEEDED: "1", NEXT_PUBLIC_PLACEHOLDER_AVATARS: "1" }),
    ).toEqual(ON);
  });

  it("match exactly the handles the demo seed creates", () => {
    const seed = readFileSync(resolve(__dirname, "../../../../tools/demo/people.py"), "utf8");
    const handles = [...seed.matchAll(/_p\(\s*"[a-z]+",\s*"[^"]+",\s*"([a-z0-9_]+)"/g)].map(
      (m) => m[1],
    );
    expect([...new Set(handles)].sort()).toEqual([...DEMO_HANDLES].sort());
  });

  it("mark only seeded handles, and only when switched on", () => {
    expect(isDemoPerson("Mira_Vale", ON)).toBe(true);
    expect(isDemoPerson("mira_vale", OFF)).toBe(false);
    expect(isDemoPerson("ghostwriter", ON)).toBe(false);
  });

  it("label a seeded public page and a placeholder avatar", () => {
    render(
      <PublicProfileView
        profile={publicFixture({ handle: "mira_vale", has_avatar: true })}
        avatarSrc="/u/mira_vale/avatar"
        demo={ON}
      />,
    );
    expect(screen.getByRole("note")).toHaveTextContent(demoCopy.profileNote);
    expect(screen.getByText(demoCopy.placeholderAvatar)).toBeInTheDocument();
  });

  it("never label a real person's page", () => {
    render(
      <PublicProfileView
        profile={publicFixture({ has_avatar: true })}
        avatarSrc="/u/ghostwriter/avatar"
        demo={{ seeded: true, placeholderAvatars: false }}
      />,
    );
    expect(screen.queryByText(demoCopy.badge)).toBeNull();
    expect(screen.queryByText(demoCopy.placeholderAvatar)).toBeNull();
  });
});
