export interface Profile {
  user_id: string;
  display_name: string | null;
  introduction: string | null;
  interests: string[];
  onboarded_at: string | null;
  created_at: string;
  updated_at: string;
}

/** What the user may send. There is deliberately no user id. */
export interface ProfileInput {
  display_name: string;
  introduction: string | null;
  interests: string[];
}

export interface Interest {
  id: string;
  label: string;
}

export interface Provider {
  id: string;
  label: string;
  summary: string;
}

export interface PromptResult {
  provider: string;
  provider_label: string;
  extraction_id: string;
  schema_version: string;
  prompt_version: string;
  issued_at: string;
  prompt: string;
  includes: { display_name: boolean; introduction: boolean; interests: string[] };
}

export type Basis = "explicit" | "mixed" | "inferred";
export type DiscoveryStatus = "proposed" | "confirmed" | "edited" | "rejected";

export interface ExtractionStatus {
  extraction_id: string;
  provider: string;
  total: number;
  received: number[];
  missing: number[];
  complete: boolean;
}

export interface ImportWarning {
  code: "dropped_sensitive" | "defaults_overridden" | "repeated_attribute";
  attribute_id: string | null;
  message: string;
}

export interface ImportResult {
  status: "imported" | "already_imported";
  submission_id: string;
  chunk_index: number;
  extraction: ExtractionStatus;
  discoveries_added: number;
  warnings: ImportWarning[];
}

export interface ExtractionSummary extends ExtractionStatus {
  first_imported_at: string;
  last_imported_at: string;
  discovery_counts: Partial<Record<DiscoveryStatus, number>>;
}

export interface Evidence {
  provider: string;
  kind: "quote" | "observation" | "inference";
  text: string;
}

export interface Discovery {
  id: string;
  attr_id: string;
  category: string;
  label: string;
  value: string;
  original_label: string;
  original_value: string;
  basis: Basis;
  confidence: number;
  status: DiscoveryStatus;
  visibility: "private" | "connections" | "public";
  evidence: Evidence[];
  source: {
    provider: string;
    extraction_id: string;
    chunk_index: number;
    chunk_total: number;
    imported_at: string;
  };
  conflict: boolean;
}

export interface ExtractionReview {
  extraction: ExtractionStatus;
  discoveries: Discovery[];
  unknowns: string[];
}

export type Decision =
  { action: "confirm" } | { action: "reject" } | { action: "edit"; label: string; value: string };

/** Counts only: the API never returns the content of what was deleted. */
export interface DeleteResult {
  extraction_id: string;
  submissions_deleted: number;
  discoveries_deleted: number;
}
