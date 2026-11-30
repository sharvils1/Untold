"use client";

import { Button, Input } from "@untold/ui";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import type { IdentityActionResult } from "@/app/app/identity/actions";

const CATEGORIES: [string, string][] = [
  ["custom", "Something else"],
  ["interest", "Interest"],
  ["value", "Value"],
  ["strength", "Strength"],
  ["communication_style", "Way of communicating"],
  ["creative_expression", "Creative expression"],
  ["goal", "Goal"],
  ["personality_trait", "Trait"],
  ["archetype", "Archetype"],
];

export interface AuthorFormProps {
  author: (body: {
    category: string;
    label: string;
    value: string;
  }) => Promise<IdentityActionResult>;
}

export function AuthorForm({ author }: AuthorFormProps) {
  const router = useRouter();
  const [category, setCategory] = useState("custom");
  const [label, setLabel] = useState("");
  const [value, setValue] = useState("");
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!label.trim() || !value.trim()) {
      setError("Both the label and the description need some text.");
      return;
    }
    setPending(true);
    setError(null);
    try {
      const result = await author({ category, label, value });
      if (result.ok) {
        setLabel("");
        setValue("");
        router.refresh();
      } else if (result.code === "unauthenticated") {
        router.replace("/sign-in?next=/app/identity");
      } else {
        setError(result.message);
      }
    } catch {
      setError("The mirror could not be reached. Nothing was saved.");
    } finally {
      setPending(false);
    }
  }

  return (
    <form onSubmit={submit} noValidate className="grid max-w-xl gap-4" aria-label="Write your own">
      <div className="flex flex-col gap-1.5">
        <label htmlFor="author-category" className="text-sm font-medium text-text">
          Kind of statement
        </label>
        <select
          id="author-category"
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          className="min-h-11 rounded-card border border-border-strong bg-bg-deep px-4 text-text focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent"
        >
          {CATEGORIES.map(([id, name]) => (
            <option key={id} value={id}>
              {name}
            </option>
          ))}
        </select>
      </div>
      <Input
        label="Label"
        value={label}
        onChange={(e) => setLabel(e.target.value)}
        hint="Up to 80 characters."
      />
      <Input
        label="Description"
        value={value}
        onChange={(e) => setValue(e.target.value)}
        hint="Up to 400 characters, one line. It starts private."
      />
      {error ? (
        <p role="alert" className="rounded-card border border-danger/60 p-2 text-sm text-danger">
          {error}
        </p>
      ) : null}
      <div>
        <Button type="submit" disabled={pending}>
          Add to my identity
        </Button>
      </div>
    </form>
  );
}
