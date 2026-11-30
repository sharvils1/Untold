import type { Basis, DiscoveryStatus, Evidence, IdentityBasis } from "@/lib/api/types";

export const basisLabel: Record<Basis, string> = {
  explicit: "Stated",
  mixed: "Stated and inferred",
  inferred: "Inferred",
};

export const basisHelp: Record<Basis, string> = {
  explicit: "Backed only by your own words or things the assistant plainly saw.",
  mixed: "Some evidence is stated and some is the assistant's own conclusion.",
  inferred: "The assistant's own conclusion. A guess until you say otherwise.",
};

export const kindLabel: Record<Evidence["kind"], string> = {
  quote: "Your words",
  observation: "Seen directly",
  inference: "Inferred",
};

export function statusLabel(status: DiscoveryStatus, providerLabel: string): string {
  switch (status) {
    case "proposed":
      return `Proposed by ${providerLabel}`;
    case "confirmed":
      return "Confirmed by you";
    case "edited":
      return "Edited by you";
    case "rejected":
      return "Rejected by you";
  }
}

/** "/attributes/2/confidence" becomes "Discovery 3, confidence". Never includes values. */
export function describePath(path: string): string {
  if (!path) return "The response";
  const parts = path.split("/").filter(Boolean);
  if (parts[0] === "attributes" && parts[1] !== undefined && /^\d+$/.test(parts[1])) {
    const rest = parts.slice(2).map((p) => (/^\d+$/.test(p) ? `item ${Number(p) + 1}` : p));
    return [`Discovery ${Number(parts[1]) + 1}`, ...rest].join(", ");
  }
  if (parts[0] === "attributes") return "The discoveries list";
  return parts.map((p) => p.replace(/_/g, " ")).join(", ");
}

export function confidenceLabel(confidence: number): string {
  return `${Math.round(confidence * 100)}%`;
}

export const shortId = (id: string) => id.slice(0, 8);

export function identityBasisLabel(basis: IdentityBasis): string {
  return basis === "user_stated" ? "Written by you" : basisLabel[basis];
}
