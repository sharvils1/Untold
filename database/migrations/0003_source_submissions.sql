-- 0003_source_submissions.sql
-- Issued extraction prompts and the structured responses users paste back (spec 03).
-- Re-runnable. Requires 0001 (Supabase auth schema, roles).
--
-- Privacy: both tables are owner-only. A submission holds the validated structured document
-- (sensitive attributes already dropped by the API). Raw pasted text is never stored.
-- Submissions are immutable: authenticated has no UPDATE and no DELETE privilege here.
-- ---------------------------------------------------------------------------------------------
create table if not exists public.extraction_requests (
  id             uuid primary key,
  user_id        uuid not null references auth.users (id) on delete cascade,
  provider       text not null
                   constraint extraction_requests_provider_valid
                   check (provider in ('chatgpt', 'claude', 'gemini', 'generic_json')),
  prompt_version text not null check (char_length(prompt_version) between 1 and 16),
  issued_at      timestamptz not null default now(),
  unique (id, user_id, provider)
);
comment on table public.extraction_requests is
  'Extraction prompts issued to a user. An import is accepted only for an id issued to its owner for the same provider.';
alter table public.extraction_requests enable row level security;
create table if not exists public.source_submissions (
  id                  uuid primary key default gen_random_uuid(),
  user_id             uuid not null,
  extraction_id       uuid not null,
  provider            text not null,
  chunk_index         smallint not null check (chunk_index between 1 and 10),
  chunk_total         smallint not null check (chunk_total between 1 and 10),
  schema_version      text not null check (char_length(schema_version) between 1 and 16),
  source_generated_at timestamptz not null,
  document            jsonb not null
                        check (jsonb_typeof(document) = 'object' and pg_column_size(document) <= 262144),
  payload_sha256      text not null check (payload_sha256 ~ '^[0-9a-f]{64}$'),
  created_at          timestamptz not null default now(),
  constraint source_submissions_chunk_in_range check (chunk_index <= chunk_total),
  constraint source_submissions_one_per_chunk unique (user_id, extraction_id, chunk_index),
  constraint source_submissions_owner_key unique (id, user_id),
  -- Same owner, same extraction and same provider as the issued prompt, enforced by the database.
  constraint source_submissions_issued_prompt
    foreign key (extraction_id, user_id, provider)
    references public.extraction_requests (id, user_id, provider) on delete cascade
);
comment on table public.source_submissions is
  'One pasted chunk, as validated structured JSON. Owner-only. Immutable. Never exposed publicly.';
alter table public.source_submissions enable row level security;
-- All chunks of one extraction must declare the same total.
create or replace function public.source_submissions_check_total()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  if exists (
    select 1 from public.source_submissions s
    where s.user_id = new.user_id and s.extraction_id = new.extraction_id
      and s.chunk_total <> new.chunk_total
  ) then
    raise exception 'chunk_total differs from earlier chunks of this extraction' using errcode = '23514';
  end if;
  return new;
end
$$;
drop trigger if exists source_submissions_check_total on public.source_submissions;
create trigger source_submissions_check_total
  before insert on public.source_submissions
  for each row execute function public.source_submissions_check_total();
-- ---------------------------------------------------------------------------------------------
revoke all on table public.extraction_requests from public, anon, authenticated;
revoke all on table public.source_submissions from public, anon, authenticated;
grant select, insert on table public.extraction_requests to authenticated;
grant select, insert on table public.source_submissions to authenticated;
grant all on table public.extraction_requests to service_role;
grant all on table public.source_submissions to service_role;
drop policy if exists extraction_requests_select_own on public.extraction_requests;
create policy extraction_requests_select_own on public.extraction_requests
  for select to authenticated using (user_id = (select auth.uid()));
drop policy if exists extraction_requests_insert_own on public.extraction_requests;
create policy extraction_requests_insert_own on public.extraction_requests
  for insert to authenticated with check (user_id = (select auth.uid()));
drop policy if exists source_submissions_select_own on public.source_submissions;
create policy source_submissions_select_own on public.source_submissions
  for select to authenticated using (user_id = (select auth.uid()));
drop policy if exists source_submissions_insert_own on public.source_submissions;
create policy source_submissions_insert_own on public.source_submissions
  for insert to authenticated with check (user_id = (select auth.uid()));
