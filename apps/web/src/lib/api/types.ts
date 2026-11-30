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
