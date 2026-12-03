"use client";

import { useEffect, useRef, useState } from "react";

/**
 * A published portrait, or an honest monogram if it cannot be loaded. The API only advertises a
 * portrait that was published, so this is a safety net for a failed or interrupted fetch: the
 * visitor never sees a broken-image icon, and nothing here claims the monogram is a picture.
 * It sends nothing and changes nothing.
 */
export function PortraitImage({
  src,
  alt,
  size,
  initial,
}: {
  src: string;
  alt: string;
  size: number;
  initial: string;
}) {
  const [failed, setFailed] = useState(false);
  const ref = useRef<HTMLImageElement>(null);

  // An error that fired before hydration is not delivered to onError: check once on mount.
  useEffect(() => {
    const img = ref.current;
    if (img && img.complete && img.naturalWidth === 0) setFailed(true);
  }, []);

  if (failed) {
    return (
      <div
        role="img"
        aria-label="No portrait available"
        className="flex size-full items-center justify-center font-display text-4xl text-accent"
      >
        {initial}
      </div>
    );
  }
  return (
    // eslint-disable-next-line @next/next/no-img-element
    <img
      ref={ref}
      src={src}
      alt={alt}
      width={size}
      height={size}
      loading="lazy"
      onError={() => setFailed(true)}
      className="size-full object-cover"
    />
  );
}
