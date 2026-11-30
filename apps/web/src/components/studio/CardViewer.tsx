"use client";

import { FORMATS, type CardContent, type CardFormat } from "@untold/card-renderer";
import { Button, Text } from "@untold/ui";
import { useState } from "react";
import { studioCopy } from "@/copy/haunted";
import { exportPng, exportSvg } from "@/lib/studio/export";
import { CardView } from "./CardView";

const formats = Object.keys(FORMATS) as CardFormat[];

/** The large preview with a format choice and the two export formats. */
export function CardViewer({ content }: { content: CardContent }) {
  const [format, setFormat] = useState<CardFormat>("portrait");
  const [message, setMessage] = useState<{ tone: "ok" | "error"; text: string } | null>(null);
  const [busy, setBusy] = useState(false);

  async function png() {
    setBusy(true);
    setMessage(null);
    try {
      setMessage({ tone: "ok", text: `Saved ${await exportPng(content, format)}.` });
    } catch (e) {
      setMessage({
        tone: "error",
        text: e instanceof Error ? e.message : "The image could not be made.",
      });
    } finally {
      setBusy(false);
    }
  }

  function svg() {
    setMessage({ tone: "ok", text: `Saved ${exportSvg(content, format)}.` });
  }

  const maxWidth =
    format === "story" ? "max-w-[22rem]" : format === "square" ? "max-w-xl" : "max-w-md";

  return (
    <div className="grid gap-4">
      <div
        className={`mx-auto w-full ${maxWidth} rounded-card shadow-[0_30px_80px_-30px_var(--purple)] motion-safe:transition-[max-width] motion-safe:duration-200`}
      >
        <CardView content={content} format={format} />
      </div>
      <fieldset className="mx-auto flex flex-wrap justify-center gap-2">
        <legend className="sr-only">Shape of the card</legend>
        {formats.map((f) => (
          <label
            key={f}
            className="inline-flex min-h-11 cursor-pointer items-center rounded-pill border border-border-strong px-4 text-sm text-muted has-[:checked]:border-accent has-[:checked]:text-accent-strong has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-accent"
          >
            <input
              type="radio"
              name="card-format"
              value={f}
              checked={format === f}
              onChange={() => setFormat(f)}
              className="sr-only"
            />
            {studioCopy.formats[f]}
          </label>
        ))}
      </fieldset>
      <div className="flex flex-wrap justify-center gap-3">
        <Button variant="secondary" onClick={png} disabled={busy}>
          Save as image (PNG)
        </Button>
        <Button variant="secondary" onClick={svg}>
          Save as vector (SVG)
        </Button>
      </div>
      {message ? (
        <Text
          role={message.tone === "error" ? "alert" : "status"}
          size="small"
          className={`text-center ${message.tone === "error" ? "text-danger" : ""}`}
        >
          {message.text}
        </Text>
      ) : null}
    </div>
  );
}
