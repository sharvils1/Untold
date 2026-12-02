/**
 * Demo-data labels. Off unless the deployment turns them on, so a real user is never labelled.
 *
 * - NEXT_PUBLIC_DEMO_SEEDED=1: the fictional people created by tools/demo/seed.py (data in people.py) are marked as
 *   demo profiles wherever they appear. Set it only where that seed was run.
 * - NEXT_PUBLIC_PLACEHOLDER_AVATARS=1: every avatar is marked as a placeholder. Set it only where
 *   the API runs the fake test provider (the local stack), whose pictures are drawn gradients.
 *
 * `DEMO_HANDLES` must equal the handles in tools/demo/people.py (checked by demo.test.ts).
 */
export const DEMO_HANDLES: readonly string[] = [
  "mira_vale",
  "oren_hale",
  "juniper_ash",
  "mirror_guest",
  "thea_marlowe",
  "ezra_quill",
  "sable_ito",
  "cassius_reed",
  "lena_okoro",
  "wren_alder",
  "dario_vance",
  "imogen_frost",
  "kit_navarro",
  "rowan_pike",
  "ines_calloway",
  "tobias_hart",
  "margot_sun",
  "nico_sandoval",
];

export interface DemoFlags {
  seeded: boolean;
  placeholderAvatars: boolean;
}

export function readDemoFlags(
  source: Record<string, string | undefined> = {
    NEXT_PUBLIC_DEMO_SEEDED: process.env.NEXT_PUBLIC_DEMO_SEEDED,
    NEXT_PUBLIC_PLACEHOLDER_AVATARS: process.env.NEXT_PUBLIC_PLACEHOLDER_AVATARS,
  },
): DemoFlags {
  return {
    seeded: source.NEXT_PUBLIC_DEMO_SEEDED === "1",
    placeholderAvatars: source.NEXT_PUBLIC_PLACEHOLDER_AVATARS === "1",
  };
}

export function isDemoPerson(handle: string, flags: DemoFlags = readDemoFlags()): boolean {
  return flags.seeded && DEMO_HANDLES.includes(handle.toLowerCase());
}

export const demoCopy = {
  badge: "Demo profile",
  badgeTitle: "A fictional person created for the UNTOLD demo. Not a real user.",
  profileNote:
    "Demo profile. This person is fictional and was created for the UNTOLD demo. Their statements and cards are sample content, not AI output about a real person.",
  placeholderAvatar: "Placeholder picture from the local test provider. Not AI-generated.",
  placeholderStudio:
    "This server uses a test picture provider. Pictures made here are drawn placeholders, not AI-generated art.",
} as const;
