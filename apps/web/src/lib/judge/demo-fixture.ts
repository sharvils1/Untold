/**
 * A static, read-only, FICTIONAL community for the judge demo routes only.
 *
 * Used when the public API has none of the demo people published (not seeded, unreachable, or the
 * handles are held by someone else). It is bundled with the app. It is NOT fetched from the API and
 * pages must say so.
 *
 * Content is copied from the PUBLIC statements in tools/demo/people.py. Private statements, source
 * evidence, email addresses and any real user data are deliberately absent. `demo-fixture.test.ts`
 * checks that against people.py.
 */
import type { PublicProfileBody } from "@/lib/api/types";
import type { DemoPerson } from "./demo-world";

/** Must equal DEMO_MARKER in demo-world.ts (a test checks it). */
const NOTE = "Demo account. A fictional person written for the UNTOLD demo.";

type S = [category: string, label: string, value: string];

function person(
  handle: string,
  name: string,
  intro: string,
  interests: [id: string, label: string][],
  statements: S[],
): DemoPerson {
  const profile: PublicProfileBody = {
    handle,
    display_name: name,
    introduction: `${NOTE} ${intro}`,
    interests: interests.map(([id, label]) => ({ id, label })),
    attributes: statements.map(([category, label, value], i) => ({
      id: `fixture-${handle}-${i + 1}`,
      category,
      label,
      value,
    })),
    cards: [],
    has_avatar: false,
  };
  return { handle, profile, source: "fixture" };
}

export const FIXTURE_PEOPLE: readonly DemoPerson[] = [
  person(
    "thea_marlowe",
    "Thea Marlowe",
    "Restores old signal lamps and reads tide tables for pleasure.",
    [
      ["history", "History"],
      ["outdoors", "Outdoors"],
      ["writing", "Writing"],
    ],
    [
      ["interest", "Lighthouses", "Visits lighthouses and reads their keepers' logs."],
      ["interest", "Folklore", "Likes the sea stories sailors told each other."],
      ["goal", "Finish a novel", "Is writing a novel about a lamp that never goes out."],
      ["creative_expression", "Tide tables", "Copies tide tables out by hand as a calming habit."],
    ],
  ),
  person(
    "ezra_quill",
    "Ezra Quill",
    "Sets type by hand and prints small books nobody asked for.",
    [
      ["crafts", "Crafts"],
      ["design", "Design"],
      ["books", "Books"],
    ],
    [
      ["interest", "Letterpress", "Prints small pamphlets on an old tabletop press."],
      ["interest", "Hand-drawn maps", "Prints maps of imaginary towns as broadsides."],
      ["strength", "Careful hands", "Notices when a margin is a hair too narrow."],
      ["value", "Slow craft", "Would rather make ten good things than a hundred fast ones."],
    ],
  ),
  person(
    "sable_ito",
    "Sable Ito",
    "Makes ambient music from recordings of stairwells and radiators.",
    [
      ["music", "Music"],
      ["technology", "Technology"],
      ["art", "Art"],
    ],
    [
      ["interest", "Field recording", "Records the hum of buildings after closing time."],
      ["interest", "Modular synthesis", "Patches slow, drifting sounds with cables."],
      ["goal", "Build a tiny organ", "Dreams of a pocket instrument made from found pipes."],
      ["communication_style", "Few words", "Answers with a short sentence and a long pause."],
    ],
  ),
  person(
    "cassius_reed",
    "Cassius Reed",
    "Designs tabletop games about small, strange places.",
    [
      ["games", "Games"],
      ["design", "Design"],
      ["humour", "Humour"],
    ],
    [
      ["interest", "Tabletop games", "Prototypes games with index cards and dice."],
      ["interest", "Hand-drawn maps", "Draws the board before the rules exist."],
      ["personality_trait", "Playful skeptic", "Tests every rule by trying to break it."],
      ["goal", "Publish a game", "Wants one game with his name on the box."],
    ],
  ),
  person(
    "lena_okoro",
    "Lena Okoro",
    "Draws plants at night, when the studio is quiet.",
    [
      ["nature", "Nature"],
      ["art", "Art"],
      ["science", "Science"],
    ],
    [
      ["interest", "Botanical drawing", "Draws leaves and seed heads in ink."],
      ["interest", "Moon gardening", "Notes how plants behave across the lunar month."],
      ["strength", "Patient observation", "Will watch one stem for an hour."],
      ["goal", "Illustrate a field guide", "Wants to illustrate a guide to night-blooming plants."],
    ],
  ),
  person(
    "wren_alder",
    "Wren Alder",
    "Counts birds before work and stars after it.",
    [
      ["animals", "Animals"],
      ["science", "Science"],
      ["outdoors", "Outdoors"],
    ],
    [
      ["interest", "Night sky", "Logs what is overhead on clear evenings."],
      ["interest", "Birdwatching", "Keeps a list of every bird seen from the same bench."],
      ["personality_trait", "Night thinker", "Thinks best outside, after dark."],
      ["goal", "Map the constellations", "Wants to learn the sky well enough to teach it."],
    ],
  ),
  person(
    "dario_vance",
    "Dario Vance",
    "Bakes at three in the morning and talks to the dough.",
    [
      ["food", "Food"],
      ["crafts", "Crafts"],
      ["podcasts", "Podcasts"],
    ],
    [
      ["interest", "Night baking", "Bakes bread in the small hours when the street is empty."],
      ["interest", "Folklore", "Collects the rituals around bread and salt."],
      ["personality_trait", "Night thinker", "Has his best ideas while kneading."],
      ["value", "Feeding people", "Believes a loaf is a good way to say hello."],
    ],
  ),
  person(
    "imogen_frost",
    "Imogen Frost",
    "Restores old film reels and watches them in silence.",
    [
      ["film", "Film"],
      ["history", "History"],
      ["photography", "Photography"],
    ],
    [
      ["interest", "Silent film", "Watches silent films without music first."],
      ["interest", "Folklore", "Looks for old stories hidden in early cinema."],
      ["strength", "Close looking", "Notices what is at the edge of the frame."],
      ["goal", "Restore a lost reel", "Hopes to bring one lost short back to a screen."],
    ],
  ),
  person(
    "kit_navarro",
    "Kit Navarro",
    "Sketches cities from rooftops and keeps the maps in a tube.",
    [
      ["travel", "Travel"],
      ["art", "Art"],
      ["design", "Design"],
    ],
    [
      ["interest", "Hand-drawn maps", "Draws neighbourhoods from memory, then checks them."],
      ["interest", "Urban sketching", "Sketches buildings on location, fast and imperfect."],
      ["personality_trait", "Night thinker", "Walks the city late to see it empty."],
      ["goal", "Draw a city atlas", "Wants a whole atlas drawn by hand."],
    ],
  ),
];
