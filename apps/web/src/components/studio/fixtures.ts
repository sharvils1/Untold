import type { CardRecord } from "@/lib/api/types";

/** Test-authored card data. Not real assistant output. */
export function cardFixture(over: Partial<CardRecord> = {}): CardRecord {
  return {
    id: "22222222-2222-4222-8222-222222222222",
    lens: "category:interest",
    version: 1,
    revision: 1,
    visibility: "private",
    origin: "generated",
    identity_revision: 3,
    identity_hash: "a".repeat(64),
    snapshot_id: null,
    variant: 0,
    content: {
      format: 1,
      lens: "category:interest",
      variant: 0,
      title: "Folklore & Maps",
      title_source: "engine",
      description: "Likes reading folk tales.",
      description_source: "engine",
      claims: [
        {
          attribute_id: "11111111-1111-4111-8111-111111111111",
          category: "interest",
          label: "Folklore",
          value: "Likes reading folk tales.",
          kind: "observed",
          basis: "explicit",
          confidence: "0.800",
        },
        {
          attribute_id: "33333333-3333-4333-8333-333333333333",
          category: "interest",
          label: "Maps",
          value: "Collects old maps.",
          kind: "inferred",
          basis: "inferred",
          confidence: "0.400",
        },
      ],
      art: {
        palette: "verdigris",
        motif: "lantern",
        composition: "framed",
        seed: "1a2b3c4d",
        source: "engine",
        rationale: "Palette and motif follow the category of the leading claim.",
      },
    },
    content_hash: "b".repeat(64),
    freshness: "current",
    claim_states: {
      "11111111-1111-4111-8111-111111111111": "current",
      "33333333-3333-4333-8333-333333333333": "current",
    },
    created_at: "2026-01-01T00:00:00Z",
    updated_at: "2026-01-01T00:00:00Z",
    ...over,
  };
}
