-- 0013_social.sql
-- Social graph and Circles (spec 10). Re-runnable. Requires 0012. Earlier migrations are not edited
-- (identity_erase() is replaced, as in 0009 to 0012).
--
-- Privacy and integrity:
--  * Every table has RLS enabled, no policies and no privilege for anon or authenticated. All reads
--    and writes go through SECURITY DEFINER functions that take the actor from auth.uid(), resolve
--    public handles internally, and refuse blocked, unpublished or self targets. The Supabase data
--    API therefore cannot be used to skip a check.
--  * People appear only by public handle, display name (if shown) and avatar flag. User ids never
--    leave the database. Unknown, unpublished and blocked targets all answer `not_found`.
--  * Discovery reads other people only through public_profile_view() (spec 09) and the viewer's own
--    attributes that are marked public. It uses no score.
--  * One connection row per pair; follows, blocks and connections cannot contradict each other
--    (guard triggers refuse a row between blocked users, for every role).
--  * Rate limits are enforced here, per user, from `social_limits` (service role edits only).
-- Error protocol: functions raise P0001 with the error code as the message.
-- ---------------------------------------------------------------------------------------------

-- ---- tables ----------------------------------------------------------------------------------
create table if not exists public.follows (
  follower_id uuid not null references auth.users (id) on delete cascade,
  followee_id uuid not null references auth.users (id) on delete cascade,
  created_at  timestamptz not null default now(),
  primary key (follower_id, followee_id),
  constraint follows_not_self check (follower_id <> followee_id)
);
create index if not exists follows_followee_idx on public.follows (followee_id);

create table if not exists public.connections (
  id           uuid primary key default gen_random_uuid(),
  user_a       uuid not null references auth.users (id) on delete cascade,
  user_b       uuid not null references auth.users (id) on delete cascade,
  requester_id uuid not null,
  status       text not null check (status in ('pending', 'accepted', 'declined')),
  created_at   timestamptz not null default now(),
  responded_at timestamptz,
  constraint connections_pair_ordered check (user_a < user_b),
  constraint connections_pair_unique unique (user_a, user_b),
  constraint connections_requester check (requester_id in (user_a, user_b)),
  constraint connections_responded check (
    (status = 'pending' and responded_at is null) or (status <> 'pending' and responded_at is not null))
);
create index if not exists connections_b_idx on public.connections (user_b);

create table if not exists public.blocks (
  id         uuid primary key default gen_random_uuid(),
  blocker_id uuid not null references auth.users (id) on delete cascade,
  blocked_id uuid not null references auth.users (id) on delete cascade,
  created_at timestamptz not null default now(),
  constraint blocks_not_self check (blocker_id <> blocked_id),
  constraint blocks_unique unique (blocker_id, blocked_id)
);
create index if not exists blocks_blocked_idx on public.blocks (blocked_id);

create table if not exists public.notifications (
  id         uuid primary key default gen_random_uuid(),
  user_id    uuid not null references auth.users (id) on delete cascade,
  kind       text not null check (kind in ('new_follower', 'connection_request',
               'connection_accepted', 'circle_join_request', 'circle_request_approved')),
  actor_id   uuid not null references auth.users (id) on delete cascade,
  ref_id     uuid,
  created_at timestamptz not null default now(),
  read_at    timestamptz
);
create index if not exists notifications_user_idx on public.notifications (user_id, created_at desc);
create unique index if not exists notifications_unread_once
  on public.notifications (user_id, kind, actor_id,
                           coalesce(ref_id, '00000000-0000-0000-0000-000000000000'::uuid))
  where read_at is null;

create table if not exists public.circles (
  id          uuid primary key default gen_random_uuid(),
  owner_id    uuid not null references auth.users (id) on delete cascade,
  name        text not null check (char_length(name) between 3 and 48 and name !~ '[[:cntrl:]]'
                                   and name = btrim(name)),
  description text check (description is null or (char_length(description) between 1 and 240
                                                  and description !~ '[[:cntrl:]]')),
  visibility  text not null check (visibility in ('public', 'private')),
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now()
);
create index if not exists circles_owner_idx on public.circles (owner_id);

create table if not exists public.circle_members (
  id        uuid primary key default gen_random_uuid(),
  circle_id uuid not null references public.circles (id) on delete cascade,
  user_id   uuid not null references auth.users (id) on delete cascade,
  role      text not null check (role in ('owner', 'moderator', 'member')),
  joined_at timestamptz not null default now(),
  constraint circle_members_unique unique (circle_id, user_id)
);
create unique index if not exists circle_one_owner on public.circle_members (circle_id) where role = 'owner';
create index if not exists circle_members_user_idx on public.circle_members (user_id);

create table if not exists public.circle_requests (
  id         uuid primary key default gen_random_uuid(),
  circle_id  uuid not null references public.circles (id) on delete cascade,
  user_id    uuid not null references auth.users (id) on delete cascade,
  status     text not null default 'pending' check (status in ('pending', 'denied')),
  created_at timestamptz not null default now(),
  decided_at timestamptz,
  constraint circle_requests_unique unique (circle_id, user_id),
  constraint circle_requests_decided check ((status = 'pending') = (decided_at is null))
);

create table if not exists public.circle_bans (
  circle_id uuid not null references public.circles (id) on delete cascade,
  user_id   uuid not null references auth.users (id) on delete cascade,
  banned_at timestamptz not null default now(),
  primary key (circle_id, user_id)
);

create table if not exists public.social_limits (
  kind     text primary key,
  per_hour integer not null check (per_hour >= 1),
  per_day  integer not null check (per_day >= 1)
);
insert into public.social_limits (kind, per_hour, per_day) values
  ('follow', 30, 100), ('connect', 10, 30), ('respond', 60, 300), ('block', 20, 60),
  ('circle_create', 3, 5), ('join', 20, 60), ('moderate', 60, 300), ('discover', 120, 600)
on conflict (kind) do nothing;

create table if not exists public.social_events (
  id         bigint generated always as identity primary key,
  user_id    uuid not null references auth.users (id) on delete cascade,
  kind       text not null,
  created_at timestamptz not null default now()
);
create index if not exists social_events_idx on public.social_events (user_id, kind, created_at);

do $$
declare t text;
begin
  foreach t in array array['follows', 'connections', 'blocks', 'notifications', 'circles',
    'circle_members', 'circle_requests', 'circle_bans', 'social_limits', 'social_events'] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('revoke all on table public.%I from public, anon, authenticated', t);
    execute format('grant all on table public.%I to service_role', t);
  end loop;
end
$$;

-- ---- internal helpers (granted to nobody) ------------------------------------------------------
create or replace function public.social_fail(p_code text, p_detail text default null)
returns void
language plpgsql
set search_path = ''
as $$
begin
  raise exception '%', p_code using errcode = 'P0001', detail = coalesce(p_detail, '');
end
$$;

create or replace function public.social_norm(p_text text)
returns text
language sql
immutable
set search_path = ''
as $$ select lower(btrim(regexp_replace(p_text, '\s+', ' ', 'g'))) $$;

create or replace function public.social_blocked(p_a uuid, p_b uuid)
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select exists (select 1 from public.blocks b
                  where (b.blocker_id = p_a and b.blocked_id = p_b)
                     or (b.blocker_id = p_b and b.blocked_id = p_a))
$$;

create or replace function public.social_published(p_user uuid)
returns boolean
language sql
stable
security definer
set search_path = ''
as $$
  select exists (select 1 from public.public_profiles p
                  where p.user_id = p_user and p.published_at is not null)
$$;

-- The only way a person is ever shown: handle, display name if chosen, avatar flag. Null if the
-- person's page is not published.
create or replace function public.social_person(p_user uuid)
returns jsonb
language sql
stable
security definer
set search_path = ''
as $$
  select jsonb_build_object(
           'handle', p.handle,
           'display_name', case when p.show_display_name
                                then (select pr.display_name from public.profiles pr
                                       where pr.user_id = p.user_id) end,
           'has_avatar', exists (select 1 from public.avatars a
                                  where a.id = p.avatar_id and a.user_id = p.user_id
                                    and a.status = 'succeeded' and a.storage_path is not null))
    from public.public_profiles p
   where p.user_id = p_user and p.published_at is not null
$$;

create or replace function public.social_hit(p_uid uuid, p_kind text)
returns void
language plpgsql
security definer
set search_path = ''
as $$
declare
  lim public.social_limits%rowtype;
  n_hour integer;
  n_day integer;
  wait integer;
begin
  perform pg_advisory_xact_lock(hashtextextended(p_uid::text || ':' || p_kind, 0));
  delete from public.social_events where user_id = p_uid and created_at < now() - interval '2 days';
  select * into lim from public.social_limits where kind = p_kind;
  if found then
    select count(*) into n_hour from public.social_events
     where user_id = p_uid and kind = p_kind and created_at > now() - interval '1 hour';
    select count(*) into n_day from public.social_events
     where user_id = p_uid and kind = p_kind and created_at > now() - interval '1 day';
    if n_hour >= lim.per_hour then
      select ceil(extract(epoch from (min(created_at) + interval '1 hour' - now())))::integer
        into wait from public.social_events
       where user_id = p_uid and kind = p_kind and created_at > now() - interval '1 hour';
      perform public.social_fail('rate_limited', greatest(wait, 1)::text);
    end if;
    if n_day >= lim.per_day then
      select ceil(extract(epoch from (min(created_at) + interval '1 day' - now())))::integer
        into wait from public.social_events
       where user_id = p_uid and kind = p_kind and created_at > now() - interval '1 day';
      perform public.social_fail('rate_limited', greatest(wait, 1)::text);
    end if;
  end if;
  insert into public.social_events (user_id, kind) values (p_uid, p_kind);
end
$$;

create or replace function public.social_require_profile(p_uid uuid)
returns void
language plpgsql
security definer
set search_path = ''
as $$
begin
  if not public.social_published(p_uid) then
    perform public.social_fail('profile_required');
  end if;
end
$$;

-- A published person other than the actor, not blocked in either direction.
create or replace function public.social_target(p_actor uuid, p_handle text)
returns uuid
language plpgsql
security definer
set search_path = ''
as $$
declare
  t uuid;
begin
  select p.user_id into t from public.public_profiles p
   where p.handle = lower(coalesce(p_handle, '')) and p.published_at is not null;
  if t is null then
    perform public.social_fail('not_found');
  end if;
  if t = p_actor then
    perform public.social_fail('invalid_target');
  end if;
  if public.social_blocked(p_actor, t) then
    perform public.social_fail('not_found');
  end if;
  return t;
end
$$;

create or replace function public.social_notify(p_user uuid, p_kind text, p_actor uuid, p_ref uuid)
returns void
language plpgsql
security definer
set search_path = ''
as $$
begin
  if p_user = p_actor or public.social_blocked(p_user, p_actor) then
    return;
  end if;
  insert into public.notifications (user_id, kind, actor_id, ref_id)
  values (p_user, p_kind, p_actor, p_ref)
  on conflict do nothing;
end
$$;

create or replace function public.social_circle_role(p_uid uuid, p_circle uuid)
returns text
language sql
stable
security definer
set search_path = ''
as $$ select m.role from public.circle_members m where m.circle_id = p_circle and m.user_id = p_uid $$;

create or replace function public.social_guard_blocked()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
declare
  a uuid;
  b uuid;
begin
  if tg_table_name = 'follows' then
    a := new.follower_id; b := new.followee_id;
  else
    a := new.user_a; b := new.user_b;
  end if;
  if public.social_blocked(a, b) then
    raise exception 'blocked users cannot be linked' using errcode = '23514';
  end if;
  return new;
end
$$;
drop trigger if exists social_guard_follows on public.follows;
create trigger social_guard_follows before insert or update on public.follows
  for each row execute function public.social_guard_blocked();
drop trigger if exists social_guard_connections on public.connections;
create trigger social_guard_connections before insert or update on public.connections
  for each row execute function public.social_guard_blocked();

-- ---- follow ------------------------------------------------------------------------------------
create or replace function public.social_follow(p_handle text)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  uid uuid := auth.uid();
  t uuid;
  n integer;
begin
  if uid is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  perform public.social_hit(uid, 'follow');
  perform public.social_require_profile(uid);
  t := public.social_target(uid, p_handle);
  insert into public.follows (follower_id, followee_id) values (uid, t) on conflict do nothing;
  get diagnostics n = row_count;
  if n = 1 then
    perform public.social_notify(t, 'new_follower', uid, null);
  end if;
  return jsonb_build_object('following', true);
end
$$;

create or replace function public.social_unfollow(p_handle text)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  uid uuid := auth.uid();
begin
  if uid is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  delete from public.follows f
   where f.follower_id = uid
     and f.followee_id = (select p.user_id from public.public_profiles p
                           where p.handle = lower(coalesce(p_handle, '')));
  return jsonb_build_object('following', false);
end
$$;

-- ---- connections -------------------------------------------------------------------------------
create or replace function public.social_connect(p_handle text)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  uid uuid := auth.uid();
  t uuid;
  a uuid;
  b uuid;
  c public.connections%rowtype;
  new_id uuid;
begin
  if uid is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  perform public.social_hit(uid, 'connect');
  perform public.social_require_profile(uid);
  t := public.social_target(uid, p_handle);
  a := least(uid, t);
  b := greatest(uid, t);
  select * into c from public.connections where user_a = a and user_b = b for update;
  if not found then
    insert into public.connections (user_a, user_b, requester_id, status)
    values (a, b, uid, 'pending') returning id into new_id;
    perform public.social_notify(t, 'connection_request', uid, new_id);
    return jsonb_build_object('state', 'pending_out', 'id', new_id);
  elsif c.status = 'accepted' then
    return jsonb_build_object('state', 'connected', 'id', c.id);
  elsif c.status = 'pending' then
    if c.requester_id = uid then
      return jsonb_build_object('state', 'pending_out', 'id', c.id);
    end if;
    update public.connections set status = 'accepted', responded_at = now() where id = c.id;
    perform public.social_notify(t, 'connection_accepted', uid, c.id);
    return jsonb_build_object('state', 'connected', 'id', c.id);
  end if;
  if c.responded_at > now() - interval '7 days' then
    perform public.social_fail(
      'cooldown', ceil(extract(epoch from (c.responded_at + interval '7 days' - now())))::text);
  end if;
  update public.connections
     set status = 'pending', requester_id = uid, responded_at = null, created_at = now()
   where id = c.id;
  perform public.social_notify(t, 'connection_request', uid, c.id);
  return jsonb_build_object('state', 'pending_out', 'id', c.id);
end
$$;

create or replace function public.social_connection_respond(p_id uuid, p_accept boolean)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  uid uuid := auth.uid();
  c public.connections%rowtype;
  other uuid;
begin
  if uid is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  perform public.social_hit(uid, 'respond');
  select * into c from public.connections
   where id = p_id and uid in (user_a, user_b) for update;
  if not found or c.requester_id = uid then
    perform public.social_fail('not_found');
  end if;
  if c.status <> 'pending' then
    perform public.social_fail('not_pending');
  end if;
  other := case when c.user_a = uid then c.user_b else c.user_a end;
  if p_accept then
    update public.connections set status = 'accepted', responded_at = now() where id = c.id;
    perform public.social_notify(other, 'connection_accepted', uid, c.id);
    return jsonb_build_object('state', 'connected', 'id', c.id);
  end if;
  update public.connections set status = 'declined', responded_at = now() where id = c.id;
  delete from public.notifications where kind = 'connection_request' and ref_id = c.id;
  return jsonb_build_object('state', 'declined', 'id', c.id);
end
$$;

-- The requester cancels a pending request, or either side removes an accepted connection.
create or replace function public.social_connection_end(p_id uuid)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  uid uuid := auth.uid();
  c public.connections%rowtype;
begin
  if uid is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  select * into c from public.connections
   where id = p_id and uid in (user_a, user_b) for update;
  if not found then
    perform public.social_fail('not_found');
  end if;
  if c.status = 'declined' or (c.status = 'pending' and c.requester_id <> uid) then
    perform public.social_fail('not_pending');
  end if;
  delete from public.connections where id = c.id;
  delete from public.notifications
   where kind in ('connection_request', 'connection_accepted') and ref_id = c.id and read_at is null;
  return jsonb_build_object('state', 'none');
end
$$;

-- ---- blocks ------------------------------------------------------------------------------------
create or replace function public.social_block(p_handle text)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  uid uuid := auth.uid();
  t uuid;
  bid uuid;
begin
  if uid is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  perform public.social_hit(uid, 'block');
  select p.user_id into t from public.public_profiles p
   where p.handle = lower(coalesce(p_handle, '')) and p.published_at is not null;
  if t is null then
    perform public.social_fail('not_found');
  end if;
  if t = uid then
    perform public.social_fail('invalid_target');
  end if;
  insert into public.blocks (blocker_id, blocked_id) values (uid, t) on conflict do nothing;
  select id into bid from public.blocks where blocker_id = uid and blocked_id = t;
  delete from public.follows
   where (follower_id = uid and followee_id = t) or (follower_id = t and followee_id = uid);
  delete from public.connections where user_a = least(uid, t) and user_b = greatest(uid, t);
  delete from public.circle_requests r
   where (r.user_id = t and r.circle_id in (select id from public.circles where owner_id = uid))
      or (r.user_id = uid and r.circle_id in (select id from public.circles where owner_id = t));
  delete from public.notifications
   where (user_id = uid and actor_id = t) or (user_id = t and actor_id = uid);
  return jsonb_build_object('blocked', true, 'id', bid);
end
$$;

create or replace function public.social_unblock(p_id uuid)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  uid uuid := auth.uid();
  n integer;
begin
  if uid is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  perform public.social_hit(uid, 'block');
  delete from public.blocks where id = p_id and blocker_id = uid;
  get diagnostics n = row_count;
  if n = 0 then
    perform public.social_fail('not_found');
  end if;
  return jsonb_build_object('blocked', false);
end
$$;

-- ---- lists -------------------------------------------------------------------------------------
-- kind: following | followers | connections | requests_in | requests_out | blocked
create or replace function public.social_people(p_kind text)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  uid uuid := auth.uid();
  out jsonb;
begin
  if uid is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  if p_kind = 'following' then
    select coalesce(jsonb_agg(e order by (e ->> 'since') desc), '[]'::jsonb) into out from (
      select jsonb_build_object('id', null, 'since', f.created_at, 'person', x.p) e
        from public.follows f cross join lateral (select public.social_person(f.followee_id) p) x
       where f.follower_id = uid and x.p is not null limit 100) s;
  elsif p_kind = 'followers' then
    select coalesce(jsonb_agg(e order by (e ->> 'since') desc), '[]'::jsonb) into out from (
      select jsonb_build_object('id', null, 'since', f.created_at, 'person', x.p) e
        from public.follows f cross join lateral (select public.social_person(f.follower_id) p) x
       where f.followee_id = uid and x.p is not null limit 100) s;
  elsif p_kind in ('connections', 'requests_in', 'requests_out') then
    select coalesce(jsonb_agg(e order by (e ->> 'since') desc), '[]'::jsonb) into out from (
      select jsonb_build_object('id', c.id, 'since', coalesce(c.responded_at, c.created_at),
                                'person', x.p) e
        from public.connections c
        cross join lateral (select public.social_person(
                 case when c.user_a = uid then c.user_b else c.user_a end) p) x
       where uid in (c.user_a, c.user_b) and x.p is not null
         and ((p_kind = 'connections' and c.status = 'accepted')
           or (p_kind = 'requests_in' and c.status = 'pending' and c.requester_id <> uid)
           or (p_kind = 'requests_out' and c.status = 'pending' and c.requester_id = uid))
       limit 100) s;
  elsif p_kind = 'blocked' then
    select coalesce(jsonb_agg(e order by (e ->> 'since') desc), '[]'::jsonb) into out from (
      select jsonb_build_object('id', b.id, 'since', b.created_at,
                                'person', public.social_person(b.blocked_id)) e
        from public.blocks b where b.blocker_id = uid limit 100) s;
  else
    perform public.social_fail('invalid_request');
  end if;
  return out;
end
$$;

create or replace function public.social_notifications(p_limit integer)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  uid uuid := auth.uid();
  items jsonb;
  unread integer;
begin
  if uid is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  select coalesce(jsonb_agg(e order by (e ->> 'created_at') desc), '[]'::jsonb) into items from (
    select jsonb_build_object(
             'id', n.id, 'kind', n.kind, 'created_at', n.created_at, 'read', n.read_at is not null,
             'actor', x.p,
             'circle', case when n.kind in ('circle_join_request', 'circle_request_approved')
                            then (select jsonb_build_object('id', c.id, 'name', c.name)
                                    from public.circles c where c.id = n.ref_id) end) e
      from public.notifications n
      cross join lateral (select public.social_person(n.actor_id) p) x
     where n.user_id = uid and x.p is not null
     order by n.created_at desc
     limit least(greatest(coalesce(p_limit, 50), 1), 100)) s;
  select count(*) into unread from public.notifications n
   where n.user_id = uid and n.read_at is null and public.social_published(n.actor_id);
  return jsonb_build_object('unread', unread, 'items', items);
end
$$;

create or replace function public.social_notifications_read(p_ids uuid[])
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  uid uuid := auth.uid();
  n integer;
begin
  if uid is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  update public.notifications set read_at = now()
   where user_id = uid and read_at is null and (p_ids is null or id = any (p_ids));
  get diagnostics n = row_count;
  return jsonb_build_object('updated', n);
end
$$;

-- ---- discovery ---------------------------------------------------------------------------------
create or replace function public.social_discover(p_limit integer, p_offset integer)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  uid uuid := auth.uid();
  my_keys text[];
  my_interests text[];
  out jsonb := '[]'::jsonb;
  r record;
  v jsonb;
  sa jsonb;
  si jsonb;
  cards jsonb;
  conn public.connections%rowtype;
  st text;
  lim integer := least(greatest(coalesce(p_limit, 20), 1), 30);
  skip integer := greatest(coalesce(p_offset, 0), 0);
begin
  if uid is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  perform public.social_hit(uid, 'discover');
  -- The viewer's matching input: only what the viewer marked public.
  select coalesce(array_agg(distinct a.category || '|' || public.social_norm(a.label)), '{}')
    into my_keys from public.public_profile_attributes(uid) a;
  select p.interests into my_interests
    from public.profiles p
    join public.public_profiles pp on pp.user_id = p.user_id and pp.show_interests
   where p.user_id = uid;
  my_interests := coalesce(my_interests, '{}');
  for r in
    with cand as (
      select pp.user_id, pp.handle, pp.published_at, pp.show_interests
        from public.public_profiles pp
       where pp.published_at is not null and pp.user_id <> uid
         and not public.social_blocked(uid, pp.user_id)),
    sa as (
      select c.user_id, count(*) n from cand c,
             lateral public.public_profile_attributes(c.user_id) a
       where (a.category || '|' || public.social_norm(a.label)) = any (my_keys)
       group by c.user_id),
    si as (
      select c.user_id, count(*) n from cand c
        join public.profiles p on p.user_id = c.user_id,
             lateral unnest(p.interests) i
       where c.show_interests and i = any (my_interests)
       group by c.user_id)
    select c.user_id, c.handle
      from cand c left join sa on sa.user_id = c.user_id left join si on si.user_id = c.user_id
     order by coalesce(sa.n, 0) + coalesce(si.n, 0) desc, c.published_at desc, c.handle
     limit lim offset skip
  loop
    v := public.public_profile_view(r.handle);
    continue when v is null;
    sa := coalesce((select jsonb_agg(jsonb_build_object('category', x ->> 'category',
                                                        'label', x ->> 'label'))
                      from jsonb_array_elements(v -> 'attributes') x
                     where (x ->> 'category') || '|' || public.social_norm(x ->> 'label')
                           = any (my_keys)), '[]'::jsonb);
    si := coalesce((select jsonb_agg(i) from jsonb_array_elements(v -> 'interests') i
                     where (i #>> '{}') = any (my_interests)), '[]'::jsonb);
    cards := coalesce((select jsonb_agg(c) from (
                select x as c from jsonb_array_elements(v -> 'cards') with ordinality t(x, n)
                 order by n limit 3) q), '[]'::jsonb);
    select * into conn from public.connections
     where user_a = least(uid, r.user_id) and user_b = greatest(uid, r.user_id);
    st := case when not found then 'none'
               when conn.status = 'accepted' then 'connected'
               when conn.status = 'declined' then 'declined'
               when conn.requester_id = uid then 'pending_out' else 'pending_in' end;
    out := out || jsonb_build_array(jsonb_build_object(
      'handle', r.handle,
      'display_name', v -> 'display_name',
      'introduction', v -> 'introduction',
      'has_avatar', v -> 'has_avatar',
      'cards', cards,
      'shared_attributes', sa,
      'shared_interests', si,
      'following', exists (select 1 from public.follows f
                            where f.follower_id = uid and f.followee_id = r.user_id),
      'connection', jsonb_build_object('state', st, 'id', case when st = 'none' then null else conn.id end)
    ));
  end loop;
  return out;
end
$$;

-- ---- circles -----------------------------------------------------------------------------------
create or replace function public.social_circle_check_text(p_name text, p_description text, p_visibility text)
returns void
language plpgsql
set search_path = ''
as $$
begin
  if p_name is null or char_length(p_name) not between 3 and 48 or p_name <> btrim(p_name)
     or p_name ~ '[[:cntrl:]]' then
    perform public.social_fail('invalid_circle', 'The name is 3 to 48 characters on one line.');
  end if;
  if p_description is not null and (char_length(p_description) not between 1 and 240
     or p_description ~ '[[:cntrl:]]') then
    perform public.social_fail('invalid_circle', 'The description is up to 240 characters on one line.');
  end if;
  if p_visibility not in ('public', 'private') then
    perform public.social_fail('invalid_circle', 'Choose public or private.');
  end if;
end
$$;

create or replace function public.social_circle_create(p_name text, p_description text, p_visibility text)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  uid uuid := auth.uid();
  cid uuid;
  d text := nullif(btrim(coalesce(p_description, '')), '');
begin
  if uid is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  perform public.social_hit(uid, 'circle_create');
  perform public.social_require_profile(uid);
  perform public.social_circle_check_text(btrim(coalesce(p_name, '')), d, p_visibility);
  if (select count(*) from public.circles where owner_id = uid) >= 5 then
    perform public.social_fail('circle_limit');
  end if;
  insert into public.circles (owner_id, name, description, visibility)
  values (uid, btrim(p_name), d, p_visibility) returning id into cid;
  insert into public.circle_members (circle_id, user_id, role) values (cid, uid, 'owner');
  return jsonb_build_object('id', cid);
end
$$;

create or replace function public.social_circle_update(
  p_id uuid, p_name text, p_description text, p_visibility text)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  uid uuid := auth.uid();
  d text := nullif(btrim(coalesce(p_description, '')), '');
begin
  if uid is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  perform public.social_hit(uid, 'moderate');
  if public.social_circle_role(uid, p_id) is distinct from 'owner' then
    perform public.social_fail('not_found');
  end if;
  perform public.social_circle_check_text(btrim(coalesce(p_name, '')), d, p_visibility);
  update public.circles set name = btrim(p_name), description = d, visibility = p_visibility,
         updated_at = now() where id = p_id;
  return jsonb_build_object('id', p_id);
end
$$;

create or replace function public.social_circle_delete(p_id uuid)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  uid uuid := auth.uid();
begin
  if uid is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  if public.social_circle_role(uid, p_id) is distinct from 'owner' then
    perform public.social_fail('not_found');
  end if;
  delete from public.notifications where kind in ('circle_join_request', 'circle_request_approved')
     and ref_id = p_id;
  delete from public.circles where id = p_id;
  return jsonb_build_object('deleted', true);
end
$$;

create or replace function public.social_circle_join(p_id uuid)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  uid uuid := auth.uid();
  c public.circles%rowtype;
  req public.circle_requests%rowtype;
  m record;
begin
  if uid is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  perform public.social_hit(uid, 'join');
  perform public.social_require_profile(uid);
  select * into c from public.circles where id = p_id;
  if not found
     or (c.owner_id <> uid and public.social_blocked(uid, c.owner_id))
     or exists (select 1 from public.circle_bans b where b.circle_id = p_id and b.user_id = uid) then
    perform public.social_fail('not_found');
  end if;
  if public.social_circle_role(uid, p_id) is not null then
    return jsonb_build_object('state', 'member');
  end if;
  if c.visibility = 'public' then
    if (select count(*) from public.circle_members where circle_id = p_id) >= 200 then
      perform public.social_fail('circle_full');
    end if;
    insert into public.circle_members (circle_id, user_id, role) values (p_id, uid, 'member');
    delete from public.circle_requests where circle_id = p_id and user_id = uid;
    return jsonb_build_object('state', 'member');
  end if;
  select * into req from public.circle_requests where circle_id = p_id and user_id = uid;
  if found and req.status = 'pending' then
    return jsonb_build_object('state', 'requested');
  end if;
  if found and req.decided_at > now() - interval '7 days' then
    perform public.social_fail(
      'cooldown', ceil(extract(epoch from (req.decided_at + interval '7 days' - now())))::text);
  end if;
  insert into public.circle_requests (circle_id, user_id) values (p_id, uid)
  on conflict (circle_id, user_id)
  do update set status = 'pending', created_at = now(), decided_at = null;
  for m in select user_id from public.circle_members
            where circle_id = p_id and role in ('owner', 'moderator') loop
    perform public.social_notify(m.user_id, 'circle_join_request', uid, p_id);
  end loop;
  return jsonb_build_object('state', 'requested');
end
$$;

create or replace function public.social_circle_leave(p_id uuid)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  uid uuid := auth.uid();
begin
  if uid is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  if public.social_circle_role(uid, p_id) = 'owner' then
    perform public.social_fail('owner_cannot_leave');
  end if;
  delete from public.circle_members where circle_id = p_id and user_id = uid;
  delete from public.circle_requests where circle_id = p_id and user_id = uid and status = 'pending';
  return jsonb_build_object('state', 'none');
end
$$;

create or replace function public.social_circle_request_respond(p_id uuid, p_approve boolean)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  uid uuid := auth.uid();
  r public.circle_requests%rowtype;
begin
  if uid is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  perform public.social_hit(uid, 'moderate');
  select * into r from public.circle_requests where id = p_id for update;
  if not found or coalesce(public.social_circle_role(uid, r.circle_id), '') not in ('owner', 'moderator') then
    perform public.social_fail('not_found');
  end if;
  if r.status <> 'pending' then
    perform public.social_fail('not_pending');
  end if;
  if p_approve then
    if (select count(*) from public.circle_members where circle_id = r.circle_id) >= 200 then
      perform public.social_fail('circle_full');
    end if;
    insert into public.circle_members (circle_id, user_id, role)
    values (r.circle_id, r.user_id, 'member') on conflict do nothing;
    delete from public.circle_requests where id = r.id;
    perform public.social_notify(r.user_id, 'circle_request_approved', uid, r.circle_id);
    return jsonb_build_object('state', 'approved');
  end if;
  update public.circle_requests set status = 'denied', decided_at = now() where id = r.id;
  delete from public.notifications
   where kind = 'circle_join_request' and ref_id = r.circle_id and actor_id = r.user_id;
  return jsonb_build_object('state', 'denied');
end
$$;

create or replace function public.social_circle_member_remove(p_member uuid, p_ban boolean)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  uid uuid := auth.uid();
  m public.circle_members%rowtype;
  mine text;
begin
  if uid is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  perform public.social_hit(uid, 'moderate');
  select * into m from public.circle_members where id = p_member for update;
  if not found then
    perform public.social_fail('not_found');
  end if;
  mine := public.social_circle_role(uid, m.circle_id);
  if mine is null or mine = 'member' then
    perform public.social_fail('not_found');
  end if;
  if m.user_id = uid then
    perform public.social_fail('use_leave');
  end if;
  if m.role = 'owner' or (mine = 'moderator' and m.role <> 'member') then
    perform public.social_fail('forbidden');
  end if;
  delete from public.circle_members where id = m.id;
  if coalesce(p_ban, false) then
    insert into public.circle_bans (circle_id, user_id) values (m.circle_id, m.user_id)
    on conflict do nothing;
    delete from public.circle_requests where circle_id = m.circle_id and user_id = m.user_id;
  end if;
  return jsonb_build_object('removed', true);
end
$$;

create or replace function public.social_circle_member_role(p_member uuid, p_role text)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  uid uuid := auth.uid();
  m public.circle_members%rowtype;
begin
  if uid is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  perform public.social_hit(uid, 'moderate');
  if p_role not in ('moderator', 'member') then
    perform public.social_fail('invalid_request');
  end if;
  select * into m from public.circle_members where id = p_member for update;
  if not found or public.social_circle_role(uid, m.circle_id) is distinct from 'owner' then
    perform public.social_fail('not_found');
  end if;
  if m.role = 'owner' then
    perform public.social_fail('forbidden');
  end if;
  if p_role = 'moderator' and m.role <> 'moderator'
     and (select count(*) from public.circle_members
           where circle_id = m.circle_id and role = 'moderator') >= 5 then
    perform public.social_fail('moderator_limit');
  end if;
  update public.circle_members set role = p_role where id = m.id;
  return jsonb_build_object('role', p_role);
end
$$;

create or replace function public.social_circle_get(p_id uuid)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  uid uuid := auth.uid();
  c public.circles%rowtype;
  role text;
  mod boolean;
  members jsonb := null;
  requests jsonb := null;
  state text;
begin
  if uid is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  select * into c from public.circles where id = p_id;
  role := public.social_circle_role(uid, p_id);
  if not found
     or (role is null and (public.social_blocked(uid, c.owner_id)
         or exists (select 1 from public.circle_bans b where b.circle_id = p_id and b.user_id = uid))) then
    perform public.social_fail('not_found');
  end if;
  mod := coalesce(role in ('owner', 'moderator'), false);
  state := case when role is not null then 'member'
                when exists (select 1 from public.circle_requests r
                              where r.circle_id = p_id and r.user_id = uid and r.status = 'pending')
                     then 'requested' else 'none' end;
  if c.visibility = 'public' or role is not null then
    select coalesce(jsonb_agg(e order by (e ->> 'rank'), (e ->> 'joined_at')), '[]'::jsonb)
      into members from (
      select jsonb_build_object(
               'member_id', case when mod then m.id end,
               'role', m.role,
               'rank', case m.role when 'owner' then 0 when 'moderator' then 1 else 2 end,
               'joined_at', m.joined_at,
               'person', public.social_person(m.user_id)) e
        from public.circle_members m where m.circle_id = p_id limit 200) s;
  end if;
  if mod then
    select coalesce(jsonb_agg(e order by (e ->> 'since')), '[]'::jsonb) into requests from (
      select jsonb_build_object('id', r.id, 'since', r.created_at, 'person', x.p) e
        from public.circle_requests r
        cross join lateral (select public.social_person(r.user_id) p) x
       where r.circle_id = p_id and r.status = 'pending' and x.p is not null limit 100) s;
  end if;
  return jsonb_build_object(
    'id', c.id, 'name', c.name, 'description', c.description, 'visibility', c.visibility,
    'created_at', c.created_at,
    'member_count', case when c.visibility = 'public' or role is not null
                         then (select count(*) from public.circle_members where circle_id = p_id) end,
    'my_role', role, 'my_state', state, 'members', members, 'requests', requests);
end
$$;

create or replace function public.social_circles_discover(p_limit integer, p_offset integer)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  uid uuid := auth.uid();
  out jsonb;
begin
  if uid is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  perform public.social_hit(uid, 'discover');
  select coalesce(jsonb_agg(e order by (e ->> 'member_count')::integer desc, (e ->> 'created_at') desc),
                  '[]'::jsonb) into out from (
    select jsonb_build_object(
             'id', c.id, 'name', c.name, 'description', c.description, 'created_at', c.created_at,
             'member_count', (select count(*) from public.circle_members m where m.circle_id = c.id),
             'my_role', public.social_circle_role(uid, c.id)) e
      from public.circles c
     where c.visibility = 'public'
       and (c.owner_id = uid or not public.social_blocked(uid, c.owner_id))
       and not exists (select 1 from public.circle_bans b where b.circle_id = c.id and b.user_id = uid)
       and public.social_published(c.owner_id)
     order by (select count(*) from public.circle_members m where m.circle_id = c.id) desc,
              c.created_at desc
     limit least(greatest(coalesce(p_limit, 20), 1), 30) offset greatest(coalesce(p_offset, 0), 0)) s;
  return out;
end
$$;

create or replace function public.social_circles_mine()
returns jsonb
language plpgsql
security definer
set search_path = ''
as $$
declare
  uid uuid := auth.uid();
begin
  if uid is null then raise exception 'not authenticated' using errcode = '28000'; end if;
  return jsonb_build_object(
    'member', coalesce((select jsonb_agg(jsonb_build_object(
        'id', c.id, 'name', c.name, 'visibility', c.visibility, 'my_role', m.role,
        'member_count', (select count(*) from public.circle_members x where x.circle_id = c.id))
        order by c.created_at)
      from public.circle_members m join public.circles c on c.id = m.circle_id
     where m.user_id = uid), '[]'::jsonb),
    'requested', coalesce((select jsonb_agg(jsonb_build_object('id', c.id, 'name', c.name)
        order by r.created_at)
      from public.circle_requests r join public.circles c on c.id = r.circle_id
     where r.user_id = uid and r.status = 'pending'), '[]'::jsonb));
end
$$;

-- ---- execute privileges ----------------------------------------------------------------------
do $$
declare f text;
begin
  foreach f in array array[
    'social_fail(text, text)', 'social_norm(text)', 'social_blocked(uuid, uuid)',
    'social_published(uuid)', 'social_person(uuid)', 'social_hit(uuid, text)',
    'social_require_profile(uuid)', 'social_target(uuid, text)',
    'social_notify(uuid, text, uuid, uuid)', 'social_circle_role(uuid, uuid)',
    'social_guard_blocked()', 'social_circle_check_text(text, text, text)'] loop
    execute format('revoke all on function public.%s from public, anon, authenticated', f);
  end loop;
  foreach f in array array[
    'social_follow(text)', 'social_unfollow(text)', 'social_connect(text)',
    'social_connection_respond(uuid, boolean)', 'social_connection_end(uuid)',
    'social_block(text)', 'social_unblock(uuid)', 'social_people(text)',
    'social_notifications(integer)', 'social_notifications_read(uuid[])',
    'social_discover(integer, integer)', 'social_circle_create(text, text, text)',
    'social_circle_update(uuid, text, text, text)', 'social_circle_delete(uuid)',
    'social_circle_join(uuid)', 'social_circle_leave(uuid)',
    'social_circle_request_respond(uuid, boolean)', 'social_circle_member_remove(uuid, boolean)',
    'social_circle_member_role(uuid, text)', 'social_circle_get(uuid)',
    'social_circles_discover(integer, integer)', 'social_circles_mine()'] loop
    execute format('revoke all on function public.%s from public, anon, authenticated', f);
    execute format('grant execute on function public.%s to authenticated, service_role', f);
  end loop;
end
$$;

-- ---- identity_erase(): also removes the user's social data -----------------------------------
-- Keeps blocks and rate-limit events on purpose: erasing must not undo a block or reset a limit.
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
  delete from public.circles where owner_id = uid;
  delete from public.circle_members where user_id = uid;
  delete from public.circle_requests where user_id = uid;
  delete from public.notifications where user_id = uid or actor_id = uid;
  delete from public.connections where uid in (user_a, user_b);
  delete from public.follows where follower_id = uid or followee_id = uid;
  delete from public.public_profiles where user_id = uid;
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
