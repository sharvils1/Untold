-- 0005_source_discoveries.sql
-- Per-source discoveries the user reviews (spec 05, first slice, before reconciliation).
-- Re-runnable. Requires 0003.
--
-- Privacy: owner-only. Every discovery starts `proposed` and `private` (enforced on insert).
-- Provenance (original label/value, evidence, basis, source submission) is immutable: the only
-- columns an authenticated user may update are label, value, status and edited_at.
-- ---------------------------------------------------------------------------------------------
create table if not exists public.discoveries (
  id             uuid primary key default gen_random_uuid(),
  user_id        uuid not null,
  submission_id  uuid not null,
  extraction_id  uuid not null,
  attr_id        text not null
                   check (char_length(attr_id) <= 80 and attr_id ~ '^[a-z0-9]+(-[a-z0-9]+)*$'),
  category       text not null check (category in (
                   'interest', 'value', 'strength', 'communication_style', 'creative_expression',
                   'goal', 'personality_trait', 'archetype', 'custom')),
  label          text not null check (char_length(label) between 1 and 80 and label !~ '[[:cntrl:]]'),
  value          text not null check (char_length(value) between 1 and 400 and value !~ '[[:cntrl:]]'),
  original_label text not null,
  original_value text not null,
  evidence       jsonb not null
                   check (jsonb_typeof(evidence) = 'array' and jsonb_array_length(evidence) between 1 and 5),
  basis          text not null check (basis in ('explicit', 'mixed', 'inferred')),
  confidence     numeric(4, 3) not null check (confidence between 0 and 1),
  status         text not null default 'proposed'
                   check (status in ('proposed', 'confirmed', 'edited', 'rejected')),
  visibility     text not null default 'private'
                   check (visibility in ('private', 'connections', 'public')),
  edited_at      timestamptz,
  created_at     timestamptz not null default now(),
  constraint discoveries_unique_per_submission unique (submission_id, attr_id),
  constraint discoveries_submission_owner
    foreign key (submission_id, user_id)
    references public.source_submissions (id, user_id) on delete cascade
);
create index if not exists discoveries_extraction_idx on public.discoveries (user_id, extraction_id);
comment on table public.discoveries is
  'AI-proposed attributes from one pasted chunk, awaiting the owner''s decision. Owner-only. Evidence is never public.';
alter table public.discoveries enable row level security;
-- Decisions only move forward from `proposed`, and a text change must be recorded as an edit.
create or replace function public.discoveries_before_update()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  if new.status = 'proposed' and old.status <> 'proposed' then
    raise exception 'a decided discovery cannot return to proposed' using errcode = '23514';
  end if;
  if (new.label, new.value) is distinct from (old.label, old.value) then
    if new.status <> 'edited' then
      raise exception 'changing label or value makes the status edited' using errcode = '23514';
    end if;
    new.edited_at := now();
  end if;
  return new;
end
$$;
drop trigger if exists discoveries_before_update on public.discoveries;
create trigger discoveries_before_update
  before update on public.discoveries
  for each row execute function public.discoveries_before_update();
revoke all on table public.discoveries from public, anon, authenticated;
grant select, insert on table public.discoveries to authenticated;
grant update (label, value, status, edited_at) on table public.discoveries to authenticated;
grant all on table public.discoveries to service_role;
drop policy if exists discoveries_select_own on public.discoveries;
create policy discoveries_select_own on public.discoveries
  for select to authenticated using (user_id = (select auth.uid()));
-- New rows are always proposed and private, whatever the caller claims.
drop policy if exists discoveries_insert_own on public.discoveries;
create policy discoveries_insert_own on public.discoveries
  for insert to authenticated
  with check (user_id = (select auth.uid()) and status = 'proposed' and visibility = 'private');
drop policy if exists discoveries_update_own on public.discoveries;
create policy discoveries_update_own on public.discoveries
  for update to authenticated
  using (user_id = (select auth.uid()))
  with check (user_id = (select auth.uid()));
