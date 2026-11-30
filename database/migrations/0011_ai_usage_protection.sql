-- 0011_ai_usage_protection.sql
-- Server-controlled AI usage limits and orphan-proof private media (spec 07 hardening).
-- Re-runnable. Requires 0010. Earlier migrations are not edited.
--
-- Why: in 0010 a signed-in user could insert, update or delete their own `ai_usage` rows through
-- the data API and so reset or dodge their quota. This migration closes that:
--  * `authenticated` can only READ its own usage rows (and not the finish token). All writes go
--    through two SECURITY DEFINER functions. The limits live in `public.ai_limits`, which only the
--    service role can change. A caller may pass lower limits than the table, never higher.
--  * A reservation is finished only with the secret token returned when it was made, once.
--  * Identity erase no longer deletes usage rows (it would reset the quota). Usage rows are
--    deleted with the account (foreign key cascade). They hold no content.
--  * Deleting an avatar row, by any path (API delete, identity erase, account deletion, a direct
--    delete), records a tombstone for its storage object. The tombstone is removed only when the
--    object is confirmed deleted, so a failure never leaves an unrecorded private object.
-- ---------------------------------------------------------------------------------------------

-- ---- limits (service-role only to change) ---------------------------------------------------
create table if not exists public.ai_limits (
  kind       text primary key check (kind in ('text', 'image')),
  per_minute integer check (per_minute is null or per_minute >= 1),
  per_hour   integer check (per_hour is null or per_hour >= 1),
  per_day    integer check (per_day is null or per_day >= 1),
  ceiling    integer check (ceiling is null or ceiling >= 1)  -- all users, last day, outcomes reserved or succeeded
);
comment on table public.ai_limits is
  'Authoritative AI limits. Callers may only be stricter. Changed by the service role only.';
insert into public.ai_limits (kind, per_minute, per_hour, per_day, ceiling) values
  ('image', 3, 5, 20, 200),
  ('text', 3, 20, null, null)
on conflict (kind) do nothing;
alter table public.ai_limits enable row level security;
revoke all on table public.ai_limits from public, anon, authenticated;
grant select on table public.ai_limits to authenticated;
grant all on table public.ai_limits to service_role;
drop policy if exists ai_limits_select on public.ai_limits;
create policy ai_limits_select on public.ai_limits for select to authenticated using (true);

-- ---- ai_usage: read-only for users ----------------------------------------------------------
alter table public.ai_usage add column if not exists finish_token text;
revoke all on table public.ai_usage from public, anon, authenticated;
grant select (id, user_id, kind, outcome, model, created_at) on table public.ai_usage to authenticated;
grant all on table public.ai_usage to service_role;
drop policy if exists ai_usage_insert_own on public.ai_usage;
drop policy if exists ai_usage_update_own on public.ai_usage;
drop function if exists public.ai_image_usage_last_day();

create or replace function public.ai_usage_reserve(
  p_kind text, p_model text, p_per_minute integer, p_per_hour integer, p_per_day integer,
  p_ceiling integer
)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  uid uuid := auth.uid();
  lim public.ai_limits%rowtype;
  windows text[] := array['minute', 'hour', 'day'];
  intervals interval[] := array[interval '1 minute', interval '1 hour', interval '1 day'];
  caps integer[];
  w text;
  i integer;
  used integer;
  oldest timestamptz;
  token text;
  new_id bigint;
begin
  if uid is null then
    raise exception 'not authenticated' using errcode = '28000';
  end if;
  if p_kind not in ('text', 'image') or p_model is null or char_length(p_model) not between 1 and 120 then
    raise exception 'invalid usage request' using errcode = '22023';
  end if;
  select * into lim from public.ai_limits where kind = p_kind;
  if not found then
    raise exception 'no limits configured' using errcode = '55000';
  end if;
  -- `least` ignores nulls: a caller can lower a limit, or add one where the table has none.
  caps := array[least(p_per_minute, lim.per_minute), least(p_per_hour, lim.per_hour),
                least(p_per_day, lim.per_day)];
  perform pg_advisory_xact_lock(hashtextextended('ai-usage:' || uid::text, 7));
  for i in 1 .. 3 loop
    w := windows[i];
    if caps[i] is null then
      continue;
    end if;
    select count(*), min(created_at) into used, oldest
      from public.ai_usage
     where user_id = uid and kind = p_kind and created_at > now() - intervals[i]
       and (case when w = 'minute' then outcome <> 'released'
                 else outcome in ('reserved', 'succeeded') end);
    if used >= caps[i] then
      return jsonb_build_object(
        'ok', false, 'reason', 'rate_limited', 'window', w,
        'retry_after', greatest(ceil(extract(epoch from (oldest + intervals[i] - now())))::integer, 1));
    end if;
  end loop;
  if p_kind = 'image' and least(p_ceiling, lim.ceiling) is not null then
    select count(*) into used from public.ai_usage
     where kind = 'image' and outcome in ('reserved', 'succeeded')
       and created_at > now() - interval '1 day';
    if used >= least(p_ceiling, lim.ceiling) then
      return jsonb_build_object('ok', false, 'reason', 'capacity_reached');
    end if;
  end if;
  token := replace(gen_random_uuid()::text, '-', '');
  insert into public.ai_usage (user_id, kind, model, finish_token)
  values (uid, p_kind, p_model, token) returning id into new_id;
  return jsonb_build_object('ok', true, 'id', new_id, 'token', token);
end
$$;
revoke all on function public.ai_usage_reserve(text, text, integer, integer, integer, integer)
  from public, anon;
grant execute on function public.ai_usage_reserve(text, text, integer, integer, integer, integer)
  to authenticated, service_role;

create or replace function public.ai_usage_finish(p_id bigint, p_token text, p_outcome text)
returns boolean
language plpgsql
security definer
set search_path = ''
as $$
declare
  n integer;
begin
  if auth.uid() is null then
    raise exception 'not authenticated' using errcode = '28000';
  end if;
  if p_outcome not in ('succeeded', 'failed', 'released') or p_token is null then
    return false;
  end if;
  update public.ai_usage
     set outcome = p_outcome, finish_token = null
   where id = p_id and user_id = auth.uid() and outcome = 'reserved' and finish_token = p_token;
  get diagnostics n = row_count;
  return n = 1;
end
$$;
revoke all on function public.ai_usage_finish(bigint, text, text) from public, anon;
grant execute on function public.ai_usage_finish(bigint, text, text) to authenticated, service_role;

-- ---- private media tombstones ---------------------------------------------------------------
create table if not exists public.media_tombstones (
  id              bigint generated always as identity primary key,
  user_id         uuid not null,  -- deliberately no foreign key: it must outlive the account
  bucket          text not null default 'avatar-drafts',
  path            text not null check (char_length(path) between 3 and 300),
  created_at      timestamptz not null default now(),
  attempts        integer not null default 0,
  last_attempt_at timestamptz,
  constraint media_tombstones_path unique (bucket, path)
);
comment on table public.media_tombstones is
  'Private storage objects whose database row is gone. Removed only once the object is deleted.';
alter table public.media_tombstones enable row level security;
revoke all on table public.media_tombstones from public, anon, authenticated;
grant all on table public.media_tombstones to service_role;

create or replace function public.avatars_tombstone()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  if old.storage_path is not null then
    insert into public.media_tombstones (user_id, path) values (old.user_id, old.storage_path)
    on conflict (bucket, path) do nothing;
  end if;
  return old;
end
$$;
revoke all on function public.avatars_tombstone() from public, anon, authenticated;
drop trigger if exists avatars_tombstone on public.avatars;
create trigger avatars_tombstone
  after delete on public.avatars
  for each row execute function public.avatars_tombstone();

-- Rows that already exist when this migration runs are covered by the trigger when deleted.

-- The maintenance job runs as the nil user id; no real account has it.
create or replace function public.media_tombstones_pending(p_limit integer)
returns setof text
language plpgsql
security definer
set search_path = ''
as $$
begin
  if auth.uid() is distinct from '00000000-0000-0000-0000-000000000000'::uuid then
    raise exception 'maintenance only' using errcode = '42501';
  end if;
  return query
    select t.path from public.media_tombstones t
     order by t.created_at, t.id limit greatest(least(p_limit, 500), 1);
end
$$;
revoke all on function public.media_tombstones_pending(integer) from public, anon;
grant execute on function public.media_tombstones_pending(integer) to authenticated, service_role;

create or replace function public.media_tombstones_failed(p_paths text[])
returns void
language plpgsql
security definer
set search_path = ''
as $$
begin
  if auth.uid() is distinct from '00000000-0000-0000-0000-000000000000'::uuid then
    raise exception 'maintenance only' using errcode = '42501';
  end if;
  update public.media_tombstones set attempts = attempts + 1, last_attempt_at = now()
   where path = any(p_paths);
end
$$;
revoke all on function public.media_tombstones_failed(text[]) from public, anon;
grant execute on function public.media_tombstones_failed(text[]) to authenticated, service_role;

-- Confirm that objects are gone. A user may confirm only paths under their own prefix.
create or replace function public.media_tombstones_ack(p_paths text[])
returns integer
language plpgsql
security definer
set search_path = ''
as $$
declare
  n integer;
begin
  if auth.uid() is null then
    raise exception 'not authenticated' using errcode = '28000';
  end if;
  delete from public.media_tombstones
   where path = any(p_paths)
     and (user_id = auth.uid()
          or auth.uid() = '00000000-0000-0000-0000-000000000000'::uuid);
  get diagnostics n = row_count;
  return n;
end
$$;
revoke all on function public.media_tombstones_ack(text[]) from public, anon;
grant execute on function public.media_tombstones_ack(text[]) to authenticated, service_role;

-- ---- identity_erase(): keeps usage rows (they back the limits) ------------------------------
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
