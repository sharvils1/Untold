-- 0008_canonical_identity.sql
-- The user's canonical identity: attributes the user has explicitly put there, their provenance,
-- revision history and immutable snapshots (spec 05). Re-runnable. Requires 0003, 0005 and 0007.
-- Earlier migrations are not edited. (There is no 0004; numbering continues.)
--
-- Privacy and integrity:
--  * Owner-only RLS on every table. Every child row references the owner together with its parent
--    (composite foreign keys), so a row can never point at another user's data.
--  * Nothing here is written by importing, reviewing or reconciling. Rows arrive only through the
--    API's explicit promotion and authoring endpoints. Rows start `private`.
--  * Provenance is a pointer to a discovery, never a copy of its evidence. Deleting a discovery
--    (import deletion, account deletion, any path) sets the pointer to null.
--  * Revisions, history and snapshots are immutable. They can be removed only by
--    `public.identity_erase()` or by deleting the account.
-- ---------------------------------------------------------------------------------------------
do $$
begin
  if not exists (
    select 1 from pg_constraint
    where conrelid = 'public.reconciliation_decisions'::regclass
      and conname = 'reconciliation_decisions_owner_key'
  ) then
    alter table public.reconciliation_decisions
      add constraint reconciliation_decisions_owner_key unique (id, user_id);
  end if;
end
$$;
-- ---- per-user profile: the revision counter and the lock row -------------------------------
create table if not exists public.identity_profiles (
  user_id    uuid primary key references auth.users (id) on delete cascade,
  revision   integer not null default 0 check (revision >= 0),
  updated_at timestamptz not null default now()
);
comment on table public.identity_profiles is
  'One row per user. `revision` counts identity changes (+1 each) and is the optimistic token.';
alter table public.identity_profiles enable row level security;
create or replace function public.identity_profiles_before_update()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  if new.user_id <> old.user_id then
    raise exception 'user_id is immutable' using errcode = '23514';
  end if;
  if new.revision <> old.revision + 1 then
    raise exception 'revision moves forward by exactly one' using errcode = '23514';
  end if;
  new.updated_at := now();
  return new;
end
$$;
drop trigger if exists identity_profiles_before_update on public.identity_profiles;
create trigger identity_profiles_before_update
  before update on public.identity_profiles
  for each row execute function public.identity_profiles_before_update();
-- ---- canonical attributes -------------------------------------------------------------------
create table if not exists public.identity_attributes (
  id                   uuid primary key default gen_random_uuid(),
  user_id              uuid not null references auth.users (id) on delete cascade,
  attr_key             text not null check (char_length(attr_key) between 1 and 260),
  origin               text not null check (origin in ('promoted', 'authored')),
  category             text not null check (category in (
                         'interest', 'value', 'strength', 'communication_style',
                         'creative_expression', 'goal', 'personality_trait', 'archetype',
                         'custom')),
  label                text not null check (char_length(label) between 1 and 80 and label !~ '[[:cntrl:]]'),
  value                text not null check (char_length(value) between 1 and 400 and value !~ '[[:cntrl:]]'),
  original_label       text not null,
  original_value       text not null,
  basis                text not null check (basis in ('explicit', 'mixed', 'inferred', 'user_stated')),
  confidence           numeric(4, 3) check (confidence is null or confidence between 0 and 1),
  status               text not null default 'confirmed'
                         check (status in ('confirmed', 'edited', 'removed')),
  visibility           text not null default 'private'
                         check (visibility in ('private', 'connections', 'public')),
  version              integer not null default 1 check (version >= 1),
  promoted_decision_id bigint,
  promoted_run_id      uuid,
  promoted_group_key   text check (promoted_group_key is null or char_length(promoted_group_key) <= 200),
  created_at           timestamptz not null default now(),
  updated_at           timestamptz not null default now(),
  removed_at           timestamptz,
  constraint identity_attributes_owner_key unique (id, user_id),
  -- Composite: a decision of another user can never be referenced. A purged decision clears only
  -- the pointer (the attribute is the user's statement and stays).
  constraint identity_attributes_decision
    foreign key (promoted_decision_id, user_id)
    references public.reconciliation_decisions (id, user_id)
    on delete set null (promoted_decision_id),
  -- Authored: the user's own words, no AI confidence, no decision. Promoted: AI basis and a group.
  constraint identity_attributes_authored_shape check (
    origin <> 'authored' or (
      basis = 'user_stated' and confidence is null and promoted_decision_id is null
      and promoted_run_id is null and promoted_group_key is null)
  ),
  constraint identity_attributes_promoted_shape check (
    origin <> 'promoted' or (
      basis <> 'user_stated' and confidence is not null and promoted_group_key is not null
      and promoted_run_id is not null)
  ),
  constraint identity_attributes_removed_is_private check (status <> 'removed' or visibility = 'private'),
  constraint identity_attributes_removed_at check ((status = 'removed') = (removed_at is not null))
);
comment on table public.identity_attributes is
  'Statements the user has put into their identity. Never holds proposed information. Owner-only.';
create unique index if not exists identity_attributes_active_key
  on public.identity_attributes (user_id, attr_key) where status <> 'removed';
create unique index if not exists identity_attributes_decision_key
  on public.identity_attributes (user_id, promoted_decision_id, attr_key)
  where promoted_decision_id is not null and status <> 'removed';
create index if not exists identity_attributes_user_idx on public.identity_attributes (user_id, status);
alter table public.identity_attributes enable row level security;
create or replace function public.identity_attributes_before_update()
returns trigger
language plpgsql
set search_path = ''
as $$
declare
  expected text;
begin
  if (new.id, new.user_id, new.attr_key, new.origin, new.category, new.original_label,
      new.original_value, new.basis, new.confidence, new.promoted_run_id,
      new.promoted_group_key, new.created_at)
     is distinct from
     (old.id, old.user_id, old.attr_key, old.origin, old.category, old.original_label,
      old.original_value, old.basis, old.confidence, old.promoted_run_id,
      old.promoted_group_key, old.created_at) then
    raise exception 'provenance and entry values are immutable' using errcode = '23514';
  end if;
  -- The foreign-key action that clears a purged decision: it changes nothing else.
  if new.promoted_decision_id is distinct from old.promoted_decision_id then
    if new.promoted_decision_id is not null
       or (new.label, new.value, new.status, new.visibility, new.version)
          is distinct from (old.label, old.value, old.status, old.visibility, old.version) then
      raise exception 'promoted_decision_id can only be cleared' using errcode = '23514';
    end if;
    return new;
  end if;
  if new.version <> old.version + 1 then
    raise exception 'version moves forward by exactly one' using errcode = '23514';
  end if;
  if old.status = 'removed' then
    if new.status = 'removed' then
      raise exception 'a removed attribute cannot change' using errcode = '23514';
    end if;
    if (new.label, new.value) is distinct from (old.label, old.value) or new.visibility <> 'private' then
      raise exception 'restoring does not change text and comes back private' using errcode = '23514';
    end if;
  end if;
  if new.status <> 'removed' then
    expected := case when (new.label, new.value) = (new.original_label, new.original_value)
                     then 'confirmed' else 'edited' end;
    if new.status <> expected then
      raise exception 'status follows the text: expected %', expected using errcode = '23514';
    end if;
  end if;
  if (new.label, new.value) is distinct from (old.label, old.value)
     and old.visibility = 'public' and new.visibility <> 'private' then
    raise exception 'editing public text makes the attribute private again' using errcode = '23514';
  end if;
  new.removed_at := case when new.status = 'removed'
                         then coalesce(old.removed_at, now()) else null end;
  new.updated_at := now();
  return new;
end
$$;
drop trigger if exists identity_attributes_before_update on public.identity_attributes;
create trigger identity_attributes_before_update
  before update on public.identity_attributes
  for each row execute function public.identity_attributes_before_update();
-- ---- provenance links -----------------------------------------------------------------------
create table if not exists public.identity_attribute_sources (
  id           uuid primary key default gen_random_uuid(),
  user_id      uuid not null,
  attribute_id uuid not null,
  discovery_id uuid,
  role         text not null check (role in ('chosen', 'supporting')),
  position     smallint not null check (position >= 0),
  constraint identity_sources_position unique (attribute_id, position),
  constraint identity_sources_attribute
    foreign key (attribute_id, user_id) references public.identity_attributes (id, user_id)
    on delete cascade,
  -- Composite: a link can only point at the same user's discovery. Deleting the discovery clears
  -- only the pointer (PostgreSQL 15+, as on Supabase); no content is kept.
  constraint identity_sources_discovery
    foreign key (discovery_id, user_id) references public.discoveries (id, user_id)
    on delete set null (discovery_id)
);
comment on table public.identity_attribute_sources is
  'Which discoveries support a promoted attribute. A pointer only; evidence is read live.';
create unique index if not exists identity_sources_discovery_once
  on public.identity_attribute_sources (attribute_id, discovery_id) where discovery_id is not null;
create index if not exists identity_sources_discovery_idx
  on public.identity_attribute_sources (discovery_id);
alter table public.identity_attribute_sources enable row level security;
create or replace function public.identity_sources_before_update()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  if new.discovery_id is not null
     or (new.id, new.user_id, new.attribute_id, new.role, new.position)
        is distinct from (old.id, old.user_id, old.attribute_id, old.role, old.position) then
    raise exception 'source links are immutable; only the pointer can be cleared'
      using errcode = '23514';
  end if;
  return new;
end
$$;
drop trigger if exists identity_sources_before_update on public.identity_attribute_sources;
create trigger identity_sources_before_update
  before update on public.identity_attribute_sources
  for each row execute function public.identity_sources_before_update();
-- ---- revisions and per-attribute history ----------------------------------------------------
create table if not exists public.identity_revisions (
  id         bigint generated always as identity primary key,
  user_id    uuid not null references auth.users (id) on delete cascade,
  revision   integer not null check (revision >= 1),
  action     text not null check (action in ('promote', 'author', 'edit', 'visibility', 'remove', 'restore')),
  created_at timestamptz not null default now(),
  constraint identity_revisions_unique unique (user_id, revision),
  constraint identity_revisions_owner_key unique (id, user_id)
);
alter table public.identity_revisions enable row level security;
create table if not exists public.identity_attribute_history (
  id           bigint generated always as identity primary key,
  user_id      uuid not null,
  revision_id  bigint not null,
  attribute_id uuid not null,
  action       text not null check (action in ('promote', 'author', 'edit', 'visibility', 'remove', 'restore')),
  before       jsonb check (before is null or jsonb_typeof(before) = 'object'),
  after        jsonb not null check (jsonb_typeof(after) = 'object'),
  created_at   timestamptz not null default now(),
  constraint identity_history_revision
    foreign key (revision_id, user_id) references public.identity_revisions (id, user_id)
    on delete cascade,
  constraint identity_history_attribute
    foreign key (attribute_id, user_id) references public.identity_attributes (id, user_id)
    on delete cascade
);
create index if not exists identity_history_attribute_idx
  on public.identity_attribute_history (attribute_id, id);
create index if not exists identity_history_revision_idx
  on public.identity_attribute_history (revision_id);
alter table public.identity_attribute_history enable row level security;
-- A revision row always carries the profile's current counter (the service bumps it first).
create or replace function public.identity_revisions_before_insert()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  if new.revision is distinct from
     (select p.revision from public.identity_profiles p where p.user_id = new.user_id) then
    raise exception 'a revision row must match the profile counter' using errcode = '23514';
  end if;
  return new;
end
$$;
drop trigger if exists identity_revisions_before_insert on public.identity_revisions;
create trigger identity_revisions_before_insert
  before insert on public.identity_revisions
  for each row execute function public.identity_revisions_before_insert();
-- ---- immutable snapshots --------------------------------------------------------------------
create table if not exists public.identity_snapshots (
  id              uuid primary key default gen_random_uuid(),
  user_id         uuid not null references auth.users (id) on delete cascade,
  version         integer not null check (version >= 1),
  revision        integer not null check (revision >= 1),
  content         jsonb not null check (jsonb_typeof(content) = 'object'),
  content_hash    text not null check (content_hash ~ '^[0-9a-f]{64}$'),
  attribute_count integer not null check (attribute_count >= 1),
  created_at      timestamptz not null default now(),
  constraint identity_snapshots_version_unique unique (user_id, version),
  constraint identity_snapshots_owner_key unique (id, user_id)
);
comment on table public.identity_snapshots is
  'Immutable copy of the user''s statements at a revision. No evidence, no provenance.';
alter table public.identity_snapshots enable row level security;
-- Immutability for revisions, history and snapshots, for every role including service_role.
-- Deleting is allowed only inside identity_erase() or once the owning account is gone.
create or replace function public.identity_forbid_change()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  if tg_op = 'UPDATE' then
    raise exception '% rows are immutable', tg_table_name using errcode = '23514';
  end if;
  if coalesce(current_setting('untold.identity_erase', true), '') = 'on'
     or not exists (select 1 from auth.users u where u.id = old.user_id) then
    return old;
  end if;
  raise exception '% rows cannot be deleted', tg_table_name using errcode = '23514';
end
$$;
revoke all on function public.identity_forbid_change() from public, anon, authenticated;
drop trigger if exists identity_revisions_immutable on public.identity_revisions;
create trigger identity_revisions_immutable
  before update or delete on public.identity_revisions
  for each row execute function public.identity_forbid_change();
drop trigger if exists identity_history_immutable on public.identity_attribute_history;
create trigger identity_history_immutable
  before update or delete on public.identity_attribute_history
  for each row execute function public.identity_forbid_change();
drop trigger if exists identity_snapshots_immutable on public.identity_snapshots;
create trigger identity_snapshots_immutable
  before update or delete on public.identity_snapshots
  for each row execute function public.identity_forbid_change();
-- ---- erase ----------------------------------------------------------------------------------
create or replace function public.identity_erase()
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  uid uuid := auth.uid();
  n_snapshots integer;
  n_revisions integer;
  n_attributes integer;
begin
  if uid is null then
    raise exception 'not authenticated' using errcode = '28000';
  end if;
  perform set_config('untold.identity_erase', 'on', true);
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
    'snapshots_deleted', n_snapshots,
    'revisions_deleted', n_revisions,
    'attributes_deleted', n_attributes
  );
end
$$;
revoke all on function public.identity_erase() from public, anon, authenticated;
grant execute on function public.identity_erase() to authenticated, service_role;
-- ---- privileges and policies ----------------------------------------------------------------
revoke all on table public.identity_profiles from public, anon, authenticated;
revoke all on table public.identity_attributes from public, anon, authenticated;
revoke all on table public.identity_attribute_sources from public, anon, authenticated;
revoke all on table public.identity_revisions from public, anon, authenticated;
revoke all on table public.identity_attribute_history from public, anon, authenticated;
revoke all on table public.identity_snapshots from public, anon, authenticated;
grant select, insert on table public.identity_profiles to authenticated;
grant update (revision) on table public.identity_profiles to authenticated;
grant select, insert on table public.identity_attributes to authenticated;
grant update (label, value, status, visibility, version) on table public.identity_attributes to authenticated;
grant select, insert on table public.identity_attribute_sources to authenticated;
grant select, insert on table public.identity_revisions to authenticated;
grant select, insert on table public.identity_attribute_history to authenticated;
grant select, insert on table public.identity_snapshots to authenticated;
grant all on table public.identity_profiles to service_role;
grant all on table public.identity_attributes to service_role;
grant all on table public.identity_attribute_sources to service_role;
grant all on table public.identity_revisions to service_role;
grant all on table public.identity_attribute_history to service_role;
grant all on table public.identity_snapshots to service_role;
drop policy if exists identity_profiles_select_own on public.identity_profiles;
create policy identity_profiles_select_own on public.identity_profiles
  for select to authenticated using (user_id = (select auth.uid()));
drop policy if exists identity_profiles_insert_own on public.identity_profiles;
create policy identity_profiles_insert_own on public.identity_profiles
  for insert to authenticated with check (user_id = (select auth.uid()) and revision = 0);
drop policy if exists identity_profiles_update_own on public.identity_profiles;
create policy identity_profiles_update_own on public.identity_profiles
  for update to authenticated
  using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
drop policy if exists identity_attributes_select_own on public.identity_attributes;
create policy identity_attributes_select_own on public.identity_attributes
  for select to authenticated using (user_id = (select auth.uid()));
-- New rows are always confirmed, private and at version 1, whatever the caller claims.
drop policy if exists identity_attributes_insert_own on public.identity_attributes;
create policy identity_attributes_insert_own on public.identity_attributes
  for insert to authenticated
  with check (user_id = (select auth.uid()) and status = 'confirmed'
              and visibility = 'private' and version = 1);
drop policy if exists identity_attributes_update_own on public.identity_attributes;
create policy identity_attributes_update_own on public.identity_attributes
  for update to authenticated
  using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
drop policy if exists identity_sources_select_own on public.identity_attribute_sources;
create policy identity_sources_select_own on public.identity_attribute_sources
  for select to authenticated using (user_id = (select auth.uid()));
drop policy if exists identity_sources_insert_own on public.identity_attribute_sources;
create policy identity_sources_insert_own on public.identity_attribute_sources
  for insert to authenticated with check (user_id = (select auth.uid()));
drop policy if exists identity_revisions_select_own on public.identity_revisions;
create policy identity_revisions_select_own on public.identity_revisions
  for select to authenticated using (user_id = (select auth.uid()));
drop policy if exists identity_revisions_insert_own on public.identity_revisions;
create policy identity_revisions_insert_own on public.identity_revisions
  for insert to authenticated with check (user_id = (select auth.uid()));
drop policy if exists identity_history_select_own on public.identity_attribute_history;
create policy identity_history_select_own on public.identity_attribute_history
  for select to authenticated using (user_id = (select auth.uid()));
drop policy if exists identity_history_insert_own on public.identity_attribute_history;
create policy identity_history_insert_own on public.identity_attribute_history
  for insert to authenticated with check (user_id = (select auth.uid()));
drop policy if exists identity_snapshots_select_own on public.identity_snapshots;
create policy identity_snapshots_select_own on public.identity_snapshots
  for select to authenticated using (user_id = (select auth.uid()));
drop policy if exists identity_snapshots_insert_own on public.identity_snapshots;
create policy identity_snapshots_insert_own on public.identity_snapshots
  for insert to authenticated with check (user_id = (select auth.uid()));
