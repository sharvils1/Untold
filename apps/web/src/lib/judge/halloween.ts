/**
 * The Halloween costume artwork for the public judge demo.
 *
 * Six pre-made WebP portraits in /public/demo/halloween, each assigned to one FICTIONAL demo
 * person from tools/demo/people.py (matched on their public statements). The images were made
 * ahead of time. They were not produced by the live UNTOLD avatar pipeline, and they depict no real
 * person: never the Kiroween judges, never a real user. `halloween.test.ts` guards the mapping.
 */
export const HALLOWEEN_LABEL = "Pre-generated Halloween demo artwork";

export interface HalloweenCharacter {
  /** File stem in /public/demo/halloween. */
  key: string;
  /** The costume character. */
  character: string;
  /** Handle of the fictional demo person wearing it. Must be in DEMO_HANDLES. */
  handle: string;
  /** That person's name, as in their fictional profile. */
  person: string;
  image: string;
  alt: string;
  /** Short, written from the person's PUBLIC statements only. */
  description: string;
}

function c(
  key: string,
  character: string,
  handle: string,
  person: string,
  scene: string,
  description: string,
): HalloweenCharacter {
  return {
    key,
    character,
    handle,
    person,
    image: `/demo/halloween/${key}.webp`,
    alt: `${HALLOWEEN_LABEL}: the ${character}, ${scene}. A costume character for ${person}, a fictional demo person.`,
    description,
  };
}

export const HALLOWEEN_CHARACTERS: readonly HalloweenCharacter[] = [
  c(
    "lantern-witch",
    "Lantern Witch",
    "thea_marlowe",
    "Thea Marlowe",
    "a witch in a purple hat holding a glowing lantern",
    "Keeps a lamp lit for the stories the sea told. Restores signal lamps and writes about one that never goes out.",
  ),
  c(
    "vampire-scholar",
    "Vampire Scholar",
    "ezra_quill",
    "Ezra Quill",
    "a pale vampire in a red-collared cloak under a full moon",
    "Sets type by hand and prints small books nobody asked for. Would rather make ten good things than a hundred fast ones.",
  ),
  c(
    "pumpkin-alchemist",
    "Pumpkin Alchemist",
    "dario_vance",
    "Dario Vance",
    "a hooded figure with a glowing pumpkin head and potion bottles",
    "Bakes bread in the small hours and talks to the dough. Believes a loaf is a good way to say hello.",
  ),
  c(
    "raven-cartographer",
    "Raven Cartographer",
    "kit_navarro",
    "Kit Navarro",
    "a raven in a wizard hat with a compass and an old map",
    "Draws whole neighbourhoods from memory, then checks them. Wants a city atlas drawn entirely by hand.",
  ),
  c(
    "ghost-artist",
    "Ghost Artist",
    "lena_okoro",
    "Lena Okoro",
    "a pale ghostly painter holding brushes in front of an easel",
    "Draws leaves and seed heads in ink when the studio is quiet. Hopes to illustrate a guide to night-blooming plants.",
  ),
  c(
    "skeleton-archivist",
    "Skeleton Archivist",
    "imogen_frost",
    "Imogen Frost",
    "a skeleton in a hooded robe reading an old book in a library",
    "Restores old film reels and watches them in silence. Notices what is at the edge of the frame.",
  ),
];

const BY_HANDLE = new Map(HALLOWEEN_CHARACTERS.map((x) => [x.handle, x]));

export function halloweenFor(handle: string | null | undefined): HalloweenCharacter | undefined {
  return handle ? BY_HANDLE.get(handle.toLowerCase()) : undefined;
}
