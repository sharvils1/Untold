-- 0009_cards.sql
-- Identity cards and their immutable revisions (spec 06). Re-runnable. Requires 0008.
-- Earlier migrations are not edited.
--
-- Privacy and integrity:
--  * Owner-only RLS. A revision references its card together with the owner (composite foreign
--    key), so a row can never point at another user's card or snapshot.
--  * Cards are private. The check constraint admits only 'private'; a later spec that adds sharing
--    must change it on purpose.
--  * Revisions are immutable and append-only. They can be deleted only with their card, inside
--    `public.identity_erase()`, or once the owner's account is gone.
--  * Cards hold copies of the user's own statements (labels and values), never evidence,
--    provider text or source ids. `identity_erase()` is replaced so it deletes cards too.
-- ---------------------------------------------------------------------------------------------
create table if not exists public.cards (
  id               uuid primary key default gen_random_uuid(),
  user_id          uuid not null references auth.users (id) on delete cascade,
  concept_key      text not null check (concept_key ~ '^[0-9a-f]{64}$'),
  lens             text not null check (char_length(lens) between 1 and 60 and lens !~ '[[:cntrl:]]'),
  version          integer not null default 1 check (version >= 1),
  current_revision integer not null default 1 check (current_revision >= 1),
  visibility       text not null default 'private' check (visibility = 'private'),
  created_at       timestamptz not null default now(),
  updated_at       timestamptz not null default now(),
  constraint cards_owner_key unique (id, user_id),
  constraint cards_concept_unique unique (user_id, concept_key)
);
comment on table public.cards is
  'A user-owned identity card. Private only. Content lives in card_revisions. Owner-only.';
create index if not exists cards_user_idx on public.cards (user_id, created_at);
alter table public.cards enable row level security;
create or replace function public.cards_before_update()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  if (new.id, new.user_id, new.concept_key, new.lens, new.visibility, new.created_at)
     is distinct from
     (old.id, old.user_id, old.concept_key, old.lens, old.visibility, old.created_at) then
    raise exception 'card identity fields are immutable' using errcode = '23514';
  end if;
  if new.version <> old.version + 1 or new.current_revision <> old.current_revision + 1 then
    raise exception 'version and revision move forward by exactly one' using errcode = '23514';
  end if;
  new.updated_at := now();
  return new;
end
$$;
drop trigger if exists cards_before_update on public.cards;
create trigger cards_before_update
  before update on public.cards
  for each row execute function public.cards_before_update();
create table if not exists public.card_revisions (
  id               bigint generated always as identity primary key,
  user_id          uuid not null,
  card_id          uuid not null,
  revision         integer not null check (revision >= 1),
  origin           text not null check (origin in ('generated', 'edited', 'regenerated')),
  identity_revision integer not null check (identity_revision >= 1),
  identity_hash    text not null check (identity_hash ~ '^[0-9a-f]{64}$'),
  snapshot_id      uuid,
  variant          integer not null default 0 check (variant >= 0),
  content          jsonb not null check (
                     jsonb_typeof(content) = 'object'
                     and content ->> 'format' = '1'
                     and jsonb_typeof(content -> 'claims') = 'array'
                     and jsonb_array_length(content -> 'claims') between 1 and 8),
  content_hash     text not null check (content_hash ~ '^[0-9a-f]{64}$'),
  created_at       timestamptz not null default now(),
  constraint card_revisions_unique unique (card_id, revision),
  constraint card_revisions_card
    foreign key (card_id, user_id) references public.cards (id, user_id) on delete cascade,
  -- Erasing a snapshot clears only the pointer; the card keeps the hash it was built from.
  constraint card_revisions_snapshot
    foreign key (snapshot_id, user_id) references public.identity_snapshots (id, user_id)
    on delete set null (snapshot_id)
);
comment on table public.card_revisions is
  'Immutable card content with the identity revision and hash it was built from. Owner-only.';
create index if not exists card_revisions_card_idx on public.card_revisions (card_id, revision);
alter table public.card_revisions enable row level security;
create or replace function public.card_revisions_guard()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  if tg_op = 'UPDATE' then
    -- The only change allowed is the foreign key clearing a erased snapshot pointer.
    if old.snapshot_id is not null and new.snapshot_id is null
       and (new.id, new.user_id, new.card_id, new.revision, new.origin, new.identity_revision,
            new.identity_hash, new.variant, new.content, new.content_hash, new.created_at)
           is not distinct from
           (old.id, old.user_id, old.card_id, old.revision, old.origin, old.identity_revision,
            old.identity_hash, old.variant, old.content, old.content_hash, old.created_at) then
      return new;
    end if;
    raise exception 'card_revisions rows are immutable' using errcode = '23514';
  end if;
  -- DELETE: with the card (cascade), inside identity_erase(), or after the account is gone.
  if coalesce(current_setting('untold.identity_erase', true), '') = 'on'
     or not exists (select 1 from public.cards c where c.id = old.card_id)
     or not exists (select 1 from auth.users u where u.id = old.user_id) then
    return old;
  end if;
  raise exception 'card_revisions rows cannot be deleted' using errcode = '23514';
end
$$;
revoke all on function public.card_revisions_guard() from public, anon, authenticated;
drop trigger if exists card_revisions_guard on public.card_revisions;
create trigger card_revisions_guard
  before update or delete on public.card_revisions
  for each row execute function public.card_revisions_guard();
-- ---- identity_erase(): now also deletes the user's cards ----------------------------------------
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
begin
  if uid is null then
    raise exception 'not authenticated' using errcode = '28000';
  end if;
  perform set_config('untold.identity_erase', 'on', true);
  delete from public.cards where user_id = uid;
  get diagnostics n_cards = row_count;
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
    'snapshots_deleted', n_snapshots,
    'revisions_deleted', n_revisions,
    'attributes_deleted', n_attributes
  );
end
$$;
revoke all on function public.identity_erase() from public, anon, authenticated;
grant execute on function public.identity_erase() to authenticated, service_role;
-- ---- privileges and policies ----------------------------------------------------------------
revoke all on table public.cards from public, anon, authenticated;
revoke all on table public.card_revisions from public, anon, authenticated;
grant select, insert, delete on table public.cards to authenticated;
grant update (version, current_revision) on table public.cards to authenticated;
grant select, insert on table public.card_revisions to authenticated;
grant all on table public.cards to service_role;
grant all on table public.card_revisions to service_role;
drop policy if exists cards_select_own on public.cards;
create policy cards_select_own on public.cards
  for select to authenticated using (user_id = (select auth.uid()));
drop policy if exists cards_insert_own on public.cards;
create policy cards_insert_own on public.cards
  for insert to authenticated
  with check (user_id = (select auth.uid()) and version = 1 and current_revision = 1
              and visibility = 'private');
drop policy if exists cards_update_own on public.cards;
create policy cards_update_own on public.cards
  for update to authenticated
  using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
drop policy if exists cards_delete_own on public.cards;
create policy cards_delete_own on public.cards
  for delete to authenticated using (user_id = (select auth.uid()));
drop policy if exists card_revisions_select_own on public.card_revisions;
create policy card_revisions_select_own on public.card_revisions
  for select to authenticated using (user_id = (select auth.uid()));
drop policy if exists card_revisions_insert_own on public.card_revisions;
create policy card_revisions_insert_own on public.card_revisions
  for insert to authenticated with check (user_id = (select auth.uid()));
