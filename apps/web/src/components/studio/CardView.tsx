import { renderCardSvg, type CardContent, type CardFormat } from "@untold/card-renderer";
import { cn } from "@untold/ui";

/**
 * A card drawn by the deterministic renderer. The SVG string is produced from structured data and
 * every piece of text in it is XML-escaped by the renderer, so it is safe to inject. The SVG carries
 * its own role, title and description.
 */
export function CardView({
  content,
  format = "portrait",
  audience,
  className,
}: {
  content: CardContent;
  format?: CardFormat;
  audience?: "owner" | "public";
  className?: string;
}) {
  return (
    <div
      className={cn("w-full [&>svg]:block [&>svg]:h-auto [&>svg]:w-full", className)}
      dangerouslySetInnerHTML={{ __html: renderCardSvg(content, { format, audience }) }}
    />
  );
}
