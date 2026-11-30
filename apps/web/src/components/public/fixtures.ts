import type { PublicProfileBody } from "@/lib/api/types";

/** Test-authored public profile. Not real data. */
export function publicFixture(over: Partial<PublicProfileBody> = {}): PublicProfileBody {
  return {
    handle: "ghostwriter",
    display_name: "Ghost Writer",
    introduction: "I write at night.",
    interests: [
      { id: "music", label: "Music" },
      { id: "books", label: "Books" },
    ],
    attributes: [
      { id: "a1", category: "interest", label: "Folklore", value: "Likes reading folk tales." },
      { id: "a2", category: "custom", label: "Night walks", value: "Walks at night to think." },
    ],
    cards: [
      {
        id: "c1",
        lens: "category:interest",
        title: "Folklore",
        description: "Likes reading folk tales.",
        claims: [
          {
            category: "interest",
            label: "Folklore",
            value: "Likes reading folk tales.",
            kind: "stated",
          },
        ],
        art: { palette: "verdigris", motif: "lantern", composition: "framed", seed: "1a2b3c4d" },
      },
    ],
    has_avatar: true,
    published_at: "2026-10-01T12:00:00+00:00",
    ...over,
  };
}
