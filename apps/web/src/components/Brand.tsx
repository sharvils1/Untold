import Link from "next/link";
import { brand } from "@/copy/haunted";

export function Brand() {
  return (
    <Link
      href="/"
      className="inline-flex min-h-11 items-center gap-2 rounded-pill font-display text-xl tracking-[0.2em] text-text focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-accent"
    >
      <svg
        aria-hidden="true"
        viewBox="0 0 24 24"
        className="size-5 text-accent"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.6"
      >
        <path d="M12 2c4 0 7 3.5 7 8v12H5V10c0-4.5 3-8 7-8Z" />
      </svg>
      {brand.name}
    </Link>
  );
}
