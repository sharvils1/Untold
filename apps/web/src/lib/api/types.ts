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

// ---- reconciliation (spec 04) -------------------------------------------------------------
export type GroupKind = "contradiction" | "variation" | "agreement" | "unique";
export type ReconAction = "accept" | "edit" | "keep_multiple" | "reject" | "defer";
export type Ambiguity =
  | "low_confidence"
  | "inferred_only"
  | "same_provider_only"
  | "internal_difference"
  | "incomplete_source";

export interface ReconRun {
  id: string;
  version: number;
  algorithm_version: string;
  source_count: number;
  observation_count: number;
  created_at: string;
}
export interface ReconClaim {
  discovery_id: string;
  extraction_id: string;
  provider: string;
  label: string;
  value: string;
  basis: Basis;
  confidence: number;
  discovery_status: DiscoveryStatus;
  evidence: Evidence[];
}
export interface ReconDecision {
  id: number;
  action: ReconAction;
  chosen_discovery_ids: string[];
  label: string | null;
  value: string | null;
  decided_at: string;
}
export interface ReconGroup {
  id: string;
  group_key: string;
  kind: GroupKind;
  category: string;
  basis: Basis;
  confidence: number | null;
  independent_providers: number;
  ambiguity: Ambiguity[];
  reason: string;
  proposed: { discovery_id: string; label: string; value: string } | null;
  claims: ReconClaim[];
  not_mentioned_by: { provider: string; extraction_id: string }[];
  decision: ReconDecision | null;
  previous_decision_outdated: boolean;
}
export interface ReconciliationView {
  run: ReconRun | null;
  stale: boolean;
  eligible_observations: number;
  sources: { extraction_id: string; provider: string; complete: boolean }[];
  single_source: boolean;
  summary: Record<GroupKind | "decided" | "deferred" | "undecided", number>;
  groups: ReconGroup[];
}
export interface ReconRunResult {
  status: "created" | "unchanged";
  run: ReconRun;
}
export interface ReconDecisionInput {
  run_id: string;
  action: ReconAction;
  expected_decision_id: number | null;
  chosen_discovery_ids?: string[];
  label?: string;
  value?: string;
}

// ---- canonical identity (spec 05) ----------------------------------------------------------
export type IdentityOrigin = "promoted" | "authored";
export type IdentityBasis = Basis | "user_stated";
export type IdentityStatus = "confirmed" | "edited" | "removed";
export type Visibility = "private" | "connections" | "public";
export type Support = "authored" | "supported" | "source_rejected" | "source_deleted";

export interface IdentityAttribute {
  id: string;
  key: string;
  origin: IdentityOrigin;
  category: string;
  label: string;
  value: string;
  original_label: string;
  original_value: string;
  basis: IdentityBasis;
  confidence: number | null;
  status: IdentityStatus;
  visibility: Visibility;
  version: number;
  promoted_decision_id: number | null;
  support: Support;
  source_count: number;
  created_at: string;
  updated_at: string;
  removed_at: string | null;
}

export interface IdentitySource {
  role: "chosen" | "supporting";
  state: "available" | "rejected" | "deleted";
  provider: string | null;
  extraction_id: string | null;
  label: string | null;
  value: string | null;
  basis: string | null;
  confidence: number | null;
  evidence: Evidence[];
}

export interface IdentityHistoryEntry {
  revision: number;
  action: string;
  before: Record<string, unknown> | null;
  after: Record<string, unknown>;
  created_at: string;
}

export interface IdentityAttributeDetail {
  attribute: IdentityAttribute;
  sources: IdentitySource[];
  history: IdentityHistoryEntry[];
}

export interface SnapshotSummary {
  id: string;
  version: number;
  revision: number;
  content_hash: string;
  attribute_count: number;
  created_at: string;
}

export interface SnapshotEntry {
  id: string;
  key: string;
  category: string;
  label: string;
  value: string;
  basis: IdentityBasis;
  confidence: string | null;
  visibility: Visibility;
  origin: IdentityOrigin;
  edited: boolean;
}

export interface Snapshot extends SnapshotSummary {
  content: { format: number; attributes: SnapshotEntry[] };
}

export interface IdentityView {
  revision: number;
  attributes: IdentityAttribute[];
  removed: IdentityAttribute[];
  latest_snapshot: SnapshotSummary | null;
}

export interface IdentityRevision {
  revision: number;
  action: string;
  created_at: string;
  changes: {
    attribute_id: string;
    action: string;
    before: Record<string, unknown> | null;
    after: Record<string, unknown>;
  }[];
}

export interface PromotionInput {
  group_id: string;
  run_id: string;
  decision_id: number;
  confirm: true;
}

export interface AttributeUpdate {
  expected_version: number;
  label?: string;
  value?: string;
  visibility?: "private" | "public";
  confirm_public?: boolean;
}

// ---- Expression Studio (spec 06) --------------------------------------------------------------

export type CardClaimState = "current" | "changed" | "removed";

export interface CardRecord {
  id: string;
  lens: string;
  version: number;
  revision: number;
  visibility: "private";
  origin: "generated" | "edited" | "regenerated" | "ai_proposed" | "ai_edited";
  provenance?: CardProvenance | null;
  identity_revision: number;
  identity_hash: string;
  snapshot_id: string | null;
  variant: number;
  content: import("@untold/card-renderer").CardContent;
  content_hash: string;
  freshness: "current" | "outdated";
  claim_states: Record<string, CardClaimState>;
  created_at: string;
  updated_at: string;
}

export interface CardList {
  identity_revision: number;
  eligible_count: number;
  minimum: number;
  limit: number;
  cards: CardRecord[];
}

export interface CardGenerateResult {
  identity_revision: number;
  created: CardRecord[];
  existing: number;
  remaining: number;
}

export interface CardEdit {
  expected_version: number;
  title?: string;
  description?: string;
  claim_ids?: string[];
  art?: { palette?: string; motif?: string; composition?: string };
}

export interface CardRegenerate {
  expected_version: number;
  expected_identity_revision: number;
  variant?: number;
  replace_my_text?: boolean;
}

export interface CardProvenance {
  proposal_id: string;
  provider: string;
  model: string;
  request_id: string | null;
  instruction_version: string;
  payload_hash: string;
}
export interface CardRevisionSummary {
  provenance?: CardProvenance | null;
  revision: number;
  origin: string;
  identity_revision: number;
  identity_hash: string;
  snapshot_id: string | null;
  variant: number;
  content_hash: string;
  title: string;
  created_at: string;
}

export interface CardRevision extends CardRevisionSummary {
  content: CardRecord["content"];
}

export interface CardClaimProvenance {
  attribute_id: string;
  state: CardClaimState;
  support: string | null;
  sources: IdentitySource[];
}

// ---- AI expression and avatars (spec 07) ------------------------------------------------------
export interface AiQuota {
  limit: number | null;
  used: number;
  left: number | null;
}
export interface AiFeature {
  available: boolean;
  reason: string | null;
  quota: Record<"minute" | "hour" | "day", AiQuota>;
}
export interface AiStatus {
  text: AiFeature;
  image: AiFeature;
  max_avatars: number;
  photo_consent_version: string;
}
export interface AiPayloadClaim {
  alias: string;
  label: string;
  value: string;
  kind: "stated" | "observed" | "inferred";
  confidence: string | null;
}
export interface AiPreview {
  identity_revision: number;
  instructions: string;
  payload: { instruction_version: string; claims: AiPayloadClaim[] };
  payload_hash: string;
  provider: string;
  model: string | null;
  available: boolean;
  quota: Record<string, AiQuota>;
}
export interface AiProposal {
  id: string;
  status: "proposed" | "accepted" | "rejected";
  identity_revision: number;
  provider: string;
  model: string;
  instruction_version: string;
  content: CardRecord["content"];
  content_hash: string;
  baseline: CardRecord["content"] | null;
  existing_card: { id: string; version: number } | null;
  card_id: string | null;
  created_at: string;
  decided_at: string | null;
}
export interface AiCreateResult {
  proposals: AiProposal[];
  rejected: string[];
  quota: Record<string, AiQuota>;
}
export interface AvatarSpec {
  mode: "archetype" | "abstract" | "photo";
  archetype: string;
  palette: string;
  motif: string;
  mood: string;
  /** Absent on avatars made before these choices existed. Describes the figure only. */
  gender_presentation?: string;
  apparent_age?: string;
  appearance_note?: string;
}
export interface AvatarPreview {
  /** The exact server-built text the provider receives. Only the preview returns it. */
  prompt: string;
  /** The validated choices, for a plain-language summary. */
  spec: AvatarSpec;
  prompt_hash: string;
  sends_photo: boolean;
  consent: { version: string; text: string } | null;
  provider: string;
  model: string | null;
  size: string;
  quality: string;
  available: boolean;
  quota: Record<string, AiQuota>;
  kept: number;
  max_avatars: number;
}
export interface Avatar {
  id: string;
  status: "pending" | "succeeded" | "failed";
  spec: AvatarSpec;
  used_photo: boolean;
  model: string;
  size: string;
  quality: string;
  selected: boolean;
  has_image: boolean;
  mime: string | null;
  bytes: number | null;
  usage: Record<string, number>;
  attempts: number;
  error_code: string | null;
  error_message: string | null;
  can_regenerate: boolean;
  created_at: string;
  finished_at: string | null;
}
export interface AvatarList {
  avatars: Avatar[];
  selected_id: string | null;
  max_avatars: number;
  quota: Record<string, AiQuota>;
}

// ---- public profiles (spec 09) ----------------------------------------------------------------
export interface PublicCard {
  id: string;
  lens: string;
  title: string;
  description: string;
  claims: {
    category: string;
    label: string;
    value: string;
    kind: "stated" | "observed" | "inferred";
  }[];
  art: {
    palette: import("@untold/card-renderer").Palette;
    motif: import("@untold/card-renderer").Motif;
    composition: import("@untold/card-renderer").Composition;
    seed: string;
  };
}

/** Exactly what a visitor receives. Built only from the API's allowlist serializer. */
export interface PublicProfileBody {
  handle: string | null;
  display_name: string | null;
  introduction: string | null;
  interests: { id: string; label: string }[];
  attributes: { id: string; category: string; label: string; value: string }[];
  cards: PublicCard[];
  has_avatar: boolean;
  published_at?: string | null;
}

export interface PublishChoices {
  show_display_name: boolean;
  show_introduction: boolean;
  show_interests: boolean;
  card_ids: string[];
  avatar_id: string | null;
}

export interface PublishState {
  handle: string | null;
  published: boolean;
  published_at: string | null;
  revision: number | null;
  url_path: string | null;
  choices: PublishChoices;
  cards: {
    id: string;
    lens: string;
    title: string;
    publishable: boolean;
    blocked_labels: string[];
  }[];
  avatars: { id: string; created_at: string; used_photo: boolean; selected: boolean }[];
  max_cards: number;
  display_name: string | null;
  has_introduction: boolean;
  interest_count: number;
}

export interface PublishPreview {
  handle: string | null;
  body: PublicProfileBody;
  preview_hash: string;
  empty: boolean;
  can_publish: boolean;
  blocked_cards: { id: string; reason: string; blocked_labels: string[] }[];
  avatar_unavailable: boolean;
  notes: string[];
  withheld: { attributes: number; cards: number };
}

// ---- social graph and Circles (spec 10) ---------------------------------------------------------
export interface SocialPerson {
  handle: string;
  display_name: string | null;
  has_avatar: boolean;
}
export type ConnectionState = "none" | "pending_out" | "pending_in" | "connected" | "declined";
export interface DiscoverItem extends SocialPerson {
  introduction: string | null;
  cards: PublicCard[];
  shared_attributes: { category: string; label: string }[];
  shared_interests: { id: string; label: string }[];
  reasons: string[];
  shared_count: number;
  following: boolean;
  connection: { state: ConnectionState; id: string | null };
}
export type PeopleKind =
  "following" | "followers" | "connections" | "requests_in" | "requests_out" | "blocked";
export interface Related {
  id: string | null;
  since: string;
  person: SocialPerson | null;
}
export interface Notice {
  id: string;
  kind:
    | "new_follower"
    | "connection_request"
    | "connection_accepted"
    | "circle_join_request"
    | "circle_request_approved";
  created_at: string;
  read: boolean;
  actor: SocialPerson;
  circle: { id: string; name: string } | null;
}
export interface Notices {
  unread: number;
  items: Notice[];
}
export type CircleRole = "owner" | "moderator" | "member";
export interface CircleCardInfo {
  id: string;
  name: string;
  description: string | null;
  created_at: string;
  member_count: number;
  my_role: CircleRole | null;
}
export interface MyCircles {
  member: {
    id: string;
    name: string;
    visibility: "public" | "private";
    my_role: CircleRole;
    member_count: number;
  }[];
  requested: { id: string; name: string }[];
}
export interface CircleDetail {
  id: string;
  name: string;
  description: string | null;
  visibility: "public" | "private";
  created_at: string;
  member_count: number | null;
  my_role: CircleRole | null;
  my_state: "none" | "requested" | "member";
  members:
    | {
        member_id: string | null;
        role: CircleRole;
        joined_at: string;
        person: SocialPerson | null;
      }[]
    | null;
  requests: { id: string; since: string; person: SocialPerson }[] | null;
}
export interface CircleInput {
  name: string;
  description: string | null;
  visibility: "public" | "private";
}
