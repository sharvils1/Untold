import type { ExtractionStatus, ImportWarning } from "@/lib/api/types";

export type ImportActionResult =
  | {
      ok: true;
      status: "imported" | "already_imported";
      chunkIndex: number;
      extraction: ExtractionStatus;
      discoveriesAdded: number;
      warnings: ImportWarning[];
    }
  | {
      ok: false;
      code: string;
      message: string;
      details?: { path: string; message: string }[];
    };

export type DecisionActionResult =
  | { ok: true }
  | {
      ok: false;
      code: "unauthenticated" | "invalid" | "not_found" | "unavailable" | "error";
      message: string;
    };

export type DeleteActionResult =
  | { ok: true }
  | {
      ok: false;
      code: "unauthenticated" | "not_found" | "unavailable" | "error";
      message: string;
    };

export type ReconActionResult =
  | { ok: true; status?: "created" | "unchanged" }
  | {
      ok: false;
      code: "unauthenticated" | "stale" | "invalid" | "not_found" | "unavailable" | "error";
      message: string;
    };
