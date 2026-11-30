-- 0010_ai_expression.sql
-- AI card proposals, avatars and usage ledger (spec 07). Re-runnable. Requires 0009.
-- Earlier migrations are not edited.
--
-- Privacy and integrity:
--  * Owner-only RLS on every new table. Everything is private; nothing here can be made public.
--  * A proposal's content is immutable. Only its decision (status, card_id, decided_at) can change,
--    once, from 'proposed'.
--  * An avatar row's request fields are immutable. A `pending` row ends once, as `succeeded`
--    (with a storage path under the owner's prefix) or `failed`. At most one avatar is selected.
--  * Rows hold no prompt text beyond the closed-vocabulary spec, no photo, no key and no model
--    output other than the validated card content. Storage objects live in a private bucket.
--  * card_revisions gains `provenance` (immutable) and two origins for AI-written revisions.
--  * `identity_erase()` is replaced so it also deletes proposals, avatars and usage rows. Storage
--    objects cannot be deleted from SQL; the API deletes them first.
-- ---------------------------------------------------------------------------------------------

-- ---- card revisions: AI origins and provenance ---------------------------------------------
alter table public.card_revisions drop constraint if exists card_revisions_origin_check;
alter table public.card_revisions
  add constraint card_revisions_origin_check
  check (origin in ('generated', 'edited', 'regenerated', 'ai_proposed', 'ai_edited'));

alter table public.card_revisions add column if not exists provenance jsonb;
alter table public.card_revisions drop constraint if exists card_revisions_provenance_check;
alter table public.card_revisions
  add constraint card_revisions_provenance_check
  check ((provenance is not null) = (origin in ('ai_proposed', 'ai_edited'))
         and (provenance is null or jsonb_typeof(provenance) = 'object'));

create or replace function public.card_revisions_guard()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  if tg_op = 'UPDATE' then
    -- The only change allowed is the foreign key clearing an erased snapshot pointer.
    if old.snapshot_id is not null and new.snapshot_id is null
       and (new.id, new.user_id, new.card_id, new.revision, new.origin, new.identity_revision,
            new.identity_hash, new.variant, new.content, new.content_hash, new.provenance,
            new.created_at)
           is not distinct from
           (old.id, old.user_id, old.card_id, old.revision, old.origin, old.identity_revision,
            old.identity_hash, old.variant, old.content, old.content_hash, old.provenance,
            old.created_at) then
      return new;
    end if;
    raise exception 'card_revisions rows are immutable' using errcode = '23514';
  end if;
  if coalesce(current_setting('untold.identity_erase', true), '') = 'on'
     or not exists (select 1 from public.cards c where c.id = old.card_id)
     or not exists (select 1 from auth.users u where u.id = old.user_id) then
    return old;
  end if;
  raise exception 'card_revisions rows cannot be deleted' using errcode = '23514';
end
$$;
revoke all on function public.card_revisions_guard() from public, anon, authenticated;

-- ---- card_proposals -------------------------------------------------------------------------
create table if not exists public.card_proposals (
  id                  uuid primary key default gen_random_uuid(),
  user_id             uuid not null references auth.users (id) on delete cascade,
  concept_key         text not null check (concept_key ~ '^[0-9a-f]{64}$'),
  attribute_ids       uuid[] not null check (cardinality(attribute_ids) between 1 and 8),
  identity_revision   integer not null check (identity_revision >= 1),
  identity_hash       text not null check (identity_hash ~ '^[0-9a-f]{64}$'),
  provider            text not null check (char_length(provider) between 1 and 40),
  model               text not null check (char_length(model) between 1 and 120),
  request_id          text check (request_id is null or char_length(request_id) <= 120),
  instruction_version text not null check (char_length(instruction_version) between 1 and 40),
  payload_hash        text not null check (payload_hash ~ '^[0-9a-f]{64}$'),
  content             jsonb not null check (
                        jsonb_typeof(content) = 'object' and content ->> 'format' = '1'
                        and jsonb_array_length(content -> 'claims') between 1 and 8),
  content_hash        text not null check (content_hash ~ '^[0-9a-f]{64}$'),
  usage               jsonb not null default '{}'::jsonb check (jsonb_typeof(usage) = 'object'),
  status              text not null default 'proposed'
                      check (status in ('proposed', 'accepted', 'rejected')),
  card_id             uuid,
  decided_at          timestamptz,
  created_at          timestamptz not null default now(),
  constraint card_proposals_owner_key unique (id, user_id),
  constraint card_proposals_decision check (
    (status = 'proposed' and card_id is null and decided_at is null)
    or (status = 'accepted' and card_id is not null and decided_at is not null)
    or (status = 'rejected' and card_id is null and decided_at is not null))
);
comment on table public.card_proposals is
  'Model-written card proposals after validation. Private. Owner-only. Never evidence or raw output.';
create index if not exists card_proposals_user_idx on public.card_proposals (user_id, created_at);
alter table public.card_proposals enable row level security;

create or replace function public.card_proposals_guard()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  if (new.id, new.user_id, new.concept_key, new.attribute_ids, new.identity_revision,
      new.identity_hash, new.provider, new.model, new.request_id, new.instruction_version,
      new.payload_hash, new.content, new.content_hash, new.usage, new.created_at)
     is distinct from
     (old.id, old.user_id, old.concept_key, old.attribute_ids, old.identity_revision,
      old.identity_hash, old.provider, old.model, old.request_id, old.instruction_version,
      old.payload_hash, old.content, old.content_hash, old.usage, old.created_at) then
    raise exception 'proposal content is immutable' using errcode = '23514';
  end if;
  if old.status <> 'proposed' then
    raise exception 'a decided proposal cannot change' using errcode = '23514';
  end if;
  return new;
end
$$;
drop trigger if exists card_proposals_guard on public.card_proposals;
create trigger card_proposals_guard
  before update on public.card_proposals
  for each row execute function public.card_proposals_guard();

-- ---- avatars --------------------------------------------------------------------------------
create table if not exists public.avatars (
  id              uuid primary key default gen_random_uuid(),
  user_id         uuid not null references auth.users (id) on delete cascade,
  status          text not null default 'pending' check (status in ('pending', 'succeeded', 'failed')),
  spec            jsonb not null check (jsonb_typeof(spec) = 'object'),
  prompt_hash     text not null check (prompt_hash ~ '^[0-9a-f]{64}$'),
  used_photo      boolean not null default false,
  consent_version text check (consent_version is null or char_length(consent_version) <= 40),
  consent_at      timestamptz,
  provider        text not null check (char_length(provider) between 1 and 40),
  model           text not null check (char_length(model) between 1 and 120),
  size            text not null check (size ~ '^[0-9]{3,4}x[0-9]{3,4}$'),
  quality         text not null check (quality in ('low', 'medium', 'high')),
  request_id      text check (request_id is null or char_length(request_id) <= 120),
  usage           jsonb not null default '{}'::jsonb check (jsonb_typeof(usage) = 'object'),
  storage_path    text,
  mime            text check (mime is null or mime in ('image/png', 'image/jpeg', 'image/webp')),
  bytes           integer check (bytes is null or bytes between 1 and 10485760),
  selected        boolean not null default false,
  error_code      text check (error_code is null or char_length(error_code) <= 40),
  attempts        integer not null default 0 check (attempts >= 0),
  created_at      timestamptz not null default now(),
  finished_at     timestamptz,
  constraint avatars_owner_key unique (id, user_id),
  constraint avatars_photo_consent check (
    not used_photo or (consent_version is not null and consent_at is not null)),
  constraint avatars_state check (
    (status = 'pending' and storage_path is null and error_code is null and finished_at is null
       and not selected)
    or (status = 'succeeded' and storage_path is not null and mime is not null
       and bytes is not null and error_code is null and finished_at is not null)
    or (status = 'failed' and storage_path is null and error_code is not null
       and finished_at is not null and not selected)),
  constraint avatars_path_owner check (
    storage_path is null or storage_path like user_id::text || '/%')
);
comment on table public.avatars is
  'Generated avatar records. Private. Owner-only. The image lives in a private storage bucket.';
create index if not exists avatars_user_idx on public.avatars (user_id, created_at);
create unique index if not exists avatars_one_selected on public.avatars (user_id) where selected;
alter table public.avatars enable row level security;

create or replace function public.avatars_guard()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  if (new.id, new.user_id, new.spec, new.prompt_hash, new.used_photo, new.consent_version,
      new.consent_at, new.provider, new.model, new.size, new.quality, new.created_at)
     is distinct from
     (old.id, old.user_id, old.spec, old.prompt_hash, old.used_photo, old.consent_version,
      old.consent_at, old.provider, old.model, old.size, old.quality, old.created_at) then
    raise exception 'avatar request fields are immutable' using errcode = '23514';
  end if;
  if old.status <> 'pending' and new.status <> old.status then
    raise exception 'a finished avatar keeps its status' using errcode = '23514';
  end if;
  if old.status <> 'pending'
     and (new.storage_path, new.mime, new.bytes, new.usage, new.request_id, new.error_code,
          new.attempts, new.finished_at)
         is distinct from
         (old.storage_path, old.mime, old.bytes, old.usage, old.request_id, old.error_code,
          old.attempts, old.finished_at) then
    raise exception 'a finished avatar cannot change' using errcode = '23514';
  end if;
  return new;
end
$$;
drop trigger if exists avatars_guard on public.avatars;
create trigger avatars_guard
  before update on public.avatars
  for each row execute function public.avatars_guard();

-- ---- ai_usage -------------------------------------------------------------------------------
create table if not exists public.ai_usage (
  id         bigint generated always as identity primary key,
  user_id    uuid not null references auth.users (id) on delete cascade,
  kind       text not null check (kind in ('text', 'image')),
  outcome    text not null default 'reserved'
             check (outcome in ('reserved', 'succeeded', 'failed', 'released')),
  model      text not null check (char_length(model) between 1 and 120),
  created_at timestamptz not null default now()
);
comment on table public.ai_usage is
  'One row per provider call attempt. No content. Counted for rate limits and quotas. Owner-only.';
create index if not exists ai_usage_user_idx on public.ai_usage (user_id, kind, created_at);
alter table public.ai_usage enable row level security;

-- Global image attempts in the last day (all users). RLS hides other users' rows, so the ceiling
-- check reads only this count through a function that returns no row data.
create or replace function public.ai_image_usage_last_day()
returns integer
language sql
stable
security definer
set search_path = ''
as $$
  select count(*)::integer from public.ai_usage
  where kind = 'image' and outcome in ('reserved', 'succeeded')
    and created_at > now() - interval '1 day'
$$;
revoke all on function public.ai_image_usage_last_day() from public, anon;
grant execute on function public.ai_image_usage_last_day() to authenticated, service_role;
-- ---- identity_erase(): now also deletes proposals, avatars and usage ------------------------
create or replace function public.identity_erase()
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  uid uuid := auth.uid();
  n_cards integer;
  n_snapshots integer;
  n_revisions integer;
  n_attributes integer;
  n_avatars integer;
  n_proposals integer;
begin
  if uid is null then
    raise exception 'not authenticated' using errcode = '28000';
  end if;
  perform set_config('untold.identity_erase', 'on', true);
  delete from public.cards where user_id = uid;
  get diagnostics n_cards = row_count;
  delete from public.card_proposals where user_id = uid;
  get diagnostics n_proposals = row_count;
  delete from public.avatars where user_id = uid;
  get diagnostics n_avatars = row_count;
  delete from public.ai_usage where user_id = uid;
  delete from public.identity_snapshots where user_id = uid;
  get diagnostics n_snapshots = row_count;
  delete from public.identity_attribute_history where user_id = uid;
  delete from public.identity_revisions where user_id = uid;
  get diagnostics n_revisions = row_count;
  delete from public.identity_attribute_sources where user_id = uid;
  delete from public.identity_attributes where user_id = uid;
  get diagnostics n_attributes = row_count;
  delete from public.identity_profiles where user_id = uid;
  perform set_config('untold.identity_erase', 'off', true);
  return jsonb_build_object(
    'cards_deleted', n_cards,
    'proposals_deleted', n_proposals,
    'avatars_deleted', n_avatars,
    'snapshots_deleted', n_snapshots,
    'revisions_deleted', n_revisions,
    'attributes_deleted', n_attributes
  );
end
$$;
revoke all on function public.identity_erase() from public, anon, authenticated;
grant execute on function public.identity_erase() to authenticated, service_role;

-- ---- privileges and policies ----------------------------------------------------------------
revoke all on table public.card_proposals from public, anon, authenticated;
revoke all on table public.avatars from public, anon, authenticated;
revoke all on table public.ai_usage from public, anon, authenticated;

grant select, insert on table public.card_proposals to authenticated;
grant update (status, card_id, decided_at) on table public.card_proposals to authenticated;
grant select, insert, delete on table public.avatars to authenticated;
grant update (status, request_id, usage, storage_path, mime, bytes, selected, error_code,
              attempts, finished_at) on table public.avatars to authenticated;
grant select, insert on table public.ai_usage to authenticated;
grant update (outcome) on table public.ai_usage to authenticated;
grant all on table public.card_proposals, public.avatars, public.ai_usage to service_role;

drop policy if exists card_proposals_select_own on public.card_proposals;
create policy card_proposals_select_own on public.card_proposals
  for select to authenticated using (user_id = (select auth.uid()));
drop policy if exists card_proposals_insert_own on public.card_proposals;
create policy card_proposals_insert_own on public.card_proposals
  for insert to authenticated
  with check (user_id = (select auth.uid()) and status = 'proposed');
drop policy if exists card_proposals_update_own on public.card_proposals;
create policy card_proposals_update_own on public.card_proposals
  for update to authenticated
  using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));

drop policy if exists avatars_select_own on public.avatars;
create policy avatars_select_own on public.avatars
  for select to authenticated using (user_id = (select auth.uid()));
drop policy if exists avatars_insert_own on public.avatars;
create policy avatars_insert_own on public.avatars
  for insert to authenticated
  with check (user_id = (select auth.uid()) and status = 'pending' and not selected);
drop policy if exists avatars_update_own on public.avatars;
create policy avatars_update_own on public.avatars
  for update to authenticated
  using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
drop policy if exists avatars_delete_own on public.avatars;
create policy avatars_delete_own on public.avatars
  for delete to authenticated using (user_id = (select auth.uid()));

drop policy if exists ai_usage_select_own on public.ai_usage;
create policy ai_usage_select_own on public.ai_usage
  for select to authenticated using (user_id = (select auth.uid()));
drop policy if exists ai_usage_insert_own on public.ai_usage;
create policy ai_usage_insert_own on public.ai_usage
  for insert to authenticated with check (user_id = (select auth.uid()));
drop policy if exists ai_usage_update_own on public.ai_usage;
create policy ai_usage_update_own on public.ai_usage
  for update to authenticated
  using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));

-- ---- private storage bucket (Supabase only; skipped where the storage schema does not exist) -
do $$
begin
  if to_regclass('storage.buckets') is not null then
    insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
    values ('avatar-drafts', 'avatar-drafts', false, 10485760,
            array['image/png', 'image/jpeg', 'image/webp'])
    on conflict (id) do update
      set public = false, file_size_limit = 10485760,
          allowed_mime_types = array['image/png', 'image/jpeg', 'image/webp'];
  end if;
end
$$;
