-- 0007_reconciliation.sql
-- Versioned cross-source reconciliation runs and the user's decisions on them (spec 04).
-- Re-runnable. Requires 0003 and 0005. Earlier migrations are not edited.
--
-- Privacy and integrity:
--  * Owner-only RLS on every table. `authenticated` may select and insert, never update or delete:
--    runs are immutable and decisions are append-only history.
--  * Runs and groups hold ids, keys, kinds and numbers only. Labels, values and evidence are read
--    from `discoveries` when displayed, so nothing a user deleted can survive inside a run.
--  * Every row references the owner together with the parent (composite foreign keys), so a row
--    can never point at another user's data.
--  * A decision never changes a discovery, an identity attribute or a visibility.
--  * Deleting a discovery, by any path, removes the groups and decisions that reference it.
-- ---------------------------------------------------------------------------------------------
do $$
begin
  if not exists (
    select 1 from pg_constraint
    where conrelid = 'public.discoveries'::regclass and conname = 'discoveries_owner_key'
  ) then
    alter table public.discoveries add constraint discoveries_owner_key unique (id, user_id);
  end if;
end
$$;

create table if not exists public.reconciliation_runs (
  id                uuid primary key default gen_random_uuid(),
  user_id           uuid not null references auth.users (id) on delete cascade,
  version           integer not null check (version >= 1),
  algorithm_version text not null check (char_length(algorithm_version) between 1 and 16),
  input_fingerprint text not null check (input_fingerprint ~ '^[0-9a-f]{64}$'),
  source_count      smallint not null check (source_count >= 0),
  observation_count integer not null check (observation_count >= 0),
  created_at        timestamptz not null default now(),
  constraint reconciliation_runs_version_unique unique (user_id, version),
  constraint reconciliation_runs_owner_key unique (id, user_id)
);
comment on table public.reconciliation_runs is
  'One immutable, versioned reconciliation of a user''s discoveries. Owner-only. Holds no content.';
alter table public.reconciliation_runs enable row level security;

create table if not exists public.reconciliation_groups (
  id                    uuid primary key default gen_random_uuid(),
  run_id                uuid not null,
  user_id               uuid not null,
  position              integer not null check (position >= 0),
  group_key             text not null check (char_length(group_key) between 1 and 200),
  kind                  text not null check (kind in ('contradiction', 'variation', 'agreement', 'unique')),
  category              text not null check (char_length(category) between 1 and 40),
  pair_id               text check (pair_id is null or char_length(pair_id) <= 40),
  basis                 text not null check (basis in ('explicit', 'mixed', 'inferred')),
  confidence            numeric(4, 3) check (confidence is null or confidence between 0 and 1),
  independent_providers smallint not null check (independent_providers >= 1),
  ambiguity             text[] not null default '{}',
  proposed_discovery_id uuid,
  group_fingerprint     text not null check (group_fingerprint ~ '^[0-9a-f]{64}$'),
  constraint reconciliation_groups_owner_key unique (id, user_id),
  constraint reconciliation_groups_position_unique unique (run_id, position),
  constraint reconciliation_groups_run
    foreign key (run_id, user_id) references public.reconciliation_runs (id, user_id)
    on delete cascade,
  -- Only agreement and unique groups carry a proposal and a combined confidence.
  constraint reconciliation_groups_proposal_kind check (
    (kind in ('agreement', 'unique')) = (proposed_discovery_id is not null)
  )
);
alter table public.reconciliation_groups enable row level security;

create table if not exists public.reconciliation_members (
  group_id     uuid not null,
  user_id      uuid not null,
  discovery_id uuid not null,
  position     integer not null check (position >= 0),
  primary key (group_id, discovery_id),
  constraint reconciliation_members_group
    foreign key (group_id, user_id) references public.reconciliation_groups (id, user_id)
    on delete cascade,
  constraint reconciliation_members_discovery
    foreign key (discovery_id, user_id) references public.discoveries (id, user_id)
    on delete cascade
);
create index if not exists reconciliation_members_discovery_idx
  on public.reconciliation_members (discovery_id);
alter table public.reconciliation_members enable row level security;

create table if not exists public.reconciliation_decisions (
  id                   bigint generated always as identity primary key,
  user_id              uuid not null references auth.users (id) on delete cascade,
  run_id               uuid not null,
  group_key            text not null check (char_length(group_key) between 1 and 200),
  group_fingerprint    text not null check (group_fingerprint ~ '^[0-9a-f]{64}$'),
  action               text not null check (action in ('accept', 'edit', 'keep_multiple', 'reject', 'defer')),
  chosen_discovery_ids uuid[] not null default '{}',
  member_ids           uuid[] not null check (cardinality(member_ids) >= 1),
  edited_label         text check (edited_label is null or (char_length(edited_label) between 1 and 80 and edited_label !~ '[[:cntrl:]]')),
  edited_value         text check (edited_value is null or (char_length(edited_value) between 1 and 400 and edited_value !~ '[[:cntrl:]]')),
  created_at           timestamptz not null default now(),
  constraint reconciliation_decisions_run
    foreign key (run_id, user_id) references public.reconciliation_runs (id, user_id)
    on delete cascade,
  constraint reconciliation_decisions_chosen_in_members check (chosen_discovery_ids <@ member_ids),
  constraint reconciliation_decisions_shape check (
    case action
      when 'accept' then cardinality(chosen_discovery_ids) = 1 and edited_label is null and edited_value is null
      when 'keep_multiple' then cardinality(chosen_discovery_ids) >= 2 and edited_label is null and edited_value is null
      when 'edit' then cardinality(chosen_discovery_ids) = 0 and edited_label is not null and edited_value is not null
      else cardinality(chosen_discovery_ids) = 0 and edited_label is null and edited_value is null
    end
  )
);
comment on table public.reconciliation_decisions is
  'Append-only history of the owner''s decisions on reconciliation groups. Not a confirmed identity.';
create index if not exists reconciliation_decisions_group_idx
  on public.reconciliation_decisions (user_id, group_key, id desc);
create index if not exists reconciliation_decisions_members_idx
  on public.reconciliation_decisions using gin (member_ids);
alter table public.reconciliation_decisions enable row level security;

-- A deleted discovery (import deletion, account deletion, any path) takes with it every group and
-- decision that referenced it, so deleted data cannot reappear in later views.
create or replace function public.discoveries_purge_reconciliation()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  delete from public.reconciliation_decisions
    where user_id = old.user_id and old.id = any (member_ids);
  delete from public.reconciliation_groups
    where user_id = old.user_id
      and id in (select m.group_id from public.reconciliation_members m
                 where m.discovery_id = old.id and m.user_id = old.user_id);
  return old;
end
$$;
revoke all on function public.discoveries_purge_reconciliation() from public, anon, authenticated;
drop trigger if exists discoveries_purge_reconciliation on public.discoveries;
create trigger discoveries_purge_reconciliation
  before delete on public.discoveries
  for each row execute function public.discoveries_purge_reconciliation();

-- ---------------------------------------------------------------------------------------------
revoke all on table public.reconciliation_runs from public, anon, authenticated;
revoke all on table public.reconciliation_groups from public, anon, authenticated;
revoke all on table public.reconciliation_members from public, anon, authenticated;
revoke all on table public.reconciliation_decisions from public, anon, authenticated;
grant select, insert on table public.reconciliation_runs to authenticated;
grant select, insert on table public.reconciliation_groups to authenticated;
grant select, insert on table public.reconciliation_members to authenticated;
grant select, insert on table public.reconciliation_decisions to authenticated;
grant all on table public.reconciliation_runs to service_role;
grant all on table public.reconciliation_groups to service_role;
grant all on table public.reconciliation_members to service_role;
grant all on table public.reconciliation_decisions to service_role;

drop policy if exists reconciliation_runs_select_own on public.reconciliation_runs;
create policy reconciliation_runs_select_own on public.reconciliation_runs
  for select to authenticated using (user_id = (select auth.uid()));
drop policy if exists reconciliation_runs_insert_own on public.reconciliation_runs;
create policy reconciliation_runs_insert_own on public.reconciliation_runs
  for insert to authenticated with check (user_id = (select auth.uid()));

drop policy if exists reconciliation_groups_select_own on public.reconciliation_groups;
create policy reconciliation_groups_select_own on public.reconciliation_groups
  for select to authenticated using (user_id = (select auth.uid()));
drop policy if exists reconciliation_groups_insert_own on public.reconciliation_groups;
create policy reconciliation_groups_insert_own on public.reconciliation_groups
  for insert to authenticated with check (user_id = (select auth.uid()));

drop policy if exists reconciliation_members_select_own on public.reconciliation_members;
create policy reconciliation_members_select_own on public.reconciliation_members
  for select to authenticated using (user_id = (select auth.uid()));
drop policy if exists reconciliation_members_insert_own on public.reconciliation_members;
create policy reconciliation_members_insert_own on public.reconciliation_members
  for insert to authenticated with check (user_id = (select auth.uid()));

drop policy if exists reconciliation_decisions_select_own on public.reconciliation_decisions;
create policy reconciliation_decisions_select_own on public.reconciliation_decisions
  for select to authenticated using (user_id = (select auth.uid()));
drop policy if exists reconciliation_decisions_insert_own on public.reconciliation_decisions;
create policy reconciliation_decisions_insert_own on public.reconciliation_decisions
  for insert to authenticated with check (user_id = (select auth.uid()));
