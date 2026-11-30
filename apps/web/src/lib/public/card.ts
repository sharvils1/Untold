import type { CardContent } from "@untold/card-renderer";
import type { PublicCard } from "@/lib/api/types";

/**
 * A public card as the renderer wants it. The renderer reads title, description, lens, claims
 * (label, value, kind) and art (palette, motif, composition, seed). Everything else it requires by
 * type is filled with neutral values that are never drawn: nothing here comes from the owner's
 * private data, because the public card never carried it.
 */
export function toRenderable(card: PublicCard): CardContent {
  return {
    format: 1,
    lens: card.lens,
    variant: 0,
    title: card.title,
    title_source: "user",
    description: card.description,
    description_source: "user",
    claims: card.claims.map((c, i) => ({
      attribute_id: `public-${i}`,
      category: c.category,
      label: c.label,
      value: c.value,
      kind: c.kind,
      basis: "explicit",
      confidence: null,
    })),
    art: { ...card.art, source: "engine", rationale: "" },
  };
}
