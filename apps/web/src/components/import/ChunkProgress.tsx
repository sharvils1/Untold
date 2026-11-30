import type { ExtractionStatus } from "@/lib/api/types";

/** Which parts of a multi-part reply have arrived. Text states, not colour alone. */
export function ChunkProgress({ status }: { status: ExtractionStatus }) {
  const parts = Array.from({ length: status.total }, (_, i) => i + 1);
  return (
    <ol aria-label="Parts of the reply" className="flex flex-wrap gap-2">
      {parts.map((n) => {
        const have = status.received.includes(n);
        return (
          <li
            key={n}
            className={
              "rounded-pill border px-3 py-1 text-sm " +
              (have ? "border-accent text-accent-strong" : "border-border-strong text-muted")
            }
          >
            Part {n} of {status.total}: {have ? "received" : "missing"}
          </li>
        );
      })}
    </ol>
  );
}
