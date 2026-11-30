-- 0012_public_profiles.sql
-- Public identity profiles (spec 09). Re-runnable. Requires 0011. Earlier migrations are not edited.
--
-- Privacy and integrity:
--  * Private by default. A public profile row starts unpublished (`published_at` is null). Only the
--    owner can read or change it. `anon` has no privilege on any table here.
--  * Anyone can read a published profile, but only through `public_profile_view(handle)`, a
--    SECURITY DEFINER function that returns an explicit allowlist of fields for rows that qualify
--    at the moment of the call: visibility `public`, status confirmed or edited, a live source (or
--    written by the user), and for cards, every claim still a qualifying attribute with the same
--    words. `public_profile_build` is the only place that decides this and no role can call it.
--  * Evidence, sources, provenance, AI origin, ids of attributes, storage paths and the user id are
--    never selected by those functions.
--  * Deleting a card removes it from the page (cascade). Deleting an avatar clears the choice
--    (`set null`). `identity_erase()` deletes the public profile too.
--  * Handles: lowercase `[a-z0-9_]`, 3 to 24 characters, unique, never reserved, frozen while
--    published. Reserved names are seeded below and mirrored in
--    services/api/app/profiles/handles.py (a test proves they are equal).
-- ---------------------------------------------------------------------------------------------

-- ---- reserved handles -----------------------------------------------------------------------
create table if not exists public.reserved_handles (
  handle text primary key check (handle = lower(handle) and handle ~ '^[a-z0-9_]{1,24}$')
);
comment on table public.reserved_handles is
  'Handles nobody can claim: product, route, role and impersonation-prone names. Not readable by API roles.';
alter table public.reserved_handles enable row level security;
revoke all on table public.reserved_handles from public, anon, authenticated;
grant all on table public.reserved_handles to service_role;

insert into public.reserved_handles (handle) values
  ('about'), ('account'), ('accounts'), ('admin'), ('administrator'), ('anon'), ('anonymous'),
  ('api'), ('app'), ('assets'), ('auth'), ('avatar'), ('avatars'), ('billing'), ('blog'),
  ('brand'), ('card'), ('cards'), ('cdn'), ('connections'), ('contact'), ('create'), ('dashboard'),
  ('delete'), ('demo'), ('design'), ('discover'), ('docs'), ('edit'), ('email'), ('everyone'),
  ('example'), ('explore'), ('faq'), ('feed'), ('follow'), ('followers'), ('following'), ('ftp'),
  ('halloween'), ('haunted'), ('haunted_mirror'), ('help'), ('home'), ('identity'), ('images'),
  ('index'), ('inbox'), ('legal'), ('login'), ('logout'), ('mail'), ('me'), ('messages'),
  ('mirror'), ('mod'), ('moderator'), ('new'), ('nobody'), ('notifications'), ('null'),
  ('official'), ('onboarding'), ('pay'), ('payments'), ('press'), ('privacy'), ('private'),
  ('profile'), ('profiles'), ('public'), ('reconcile'), ('register'), ('review'), ('root'),
  ('search'), ('security'), ('settings'), ('signin'), ('sign_in'), ('signout'), ('sign_out'),
  ('signup'), ('sign_up'), ('staff'), ('static'), ('status'), ('studio'), ('summon'),
  ('support'), ('system'), ('team'), ('terms'), ('test'), ('tos'), ('u'), ('undefined'),
  ('untold'), ('user'), ('users'), ('www'), ('you')
on conflict do nothing;

-- ---- the publication row --------------------------------------------------------------------
create table if not exists public.public_profiles (
  user_id           uuid primary key references auth.users (id) on delete cascade,
  handle            text not null unique check (handle ~ '^[a-z0-9_]{3,24}$'),
  published_at      timestamptz,
  show_display_name boolean not null default false,
  show_introduction boolean not null default false,
  show_interests    boolean not null default false,
  avatar_id         uuid,
  revision          integer not null default 1 check (revision >= 1),
  created_at        timestamptz not null default now(),
  updated_at        timestamptz not null default now(),
  -- A deleted avatar clears only the pointer. Composite: another user's avatar can never be chosen.
  constraint public_profiles_avatar
    foreign key (avatar_id, user_id) references public.avatars (id, user_id)
    on delete set null (avatar_id)
);
comment on table public.public_profiles is
  'One row per user who claimed a handle. Unpublished until published_at is set. Owner-only; the public reads only through public_profile_view().';
comment on column public.public_profiles.handle is 'Lowercase, unique, not reserved, frozen while published.';
comment on column public.public_profiles.revision is 'Counts changes to this row (+1 each update, by trigger).';
alter table public.public_profiles enable row level security;

create table if not exists public.public_profile_cards (
  user_id  uuid not null references public.public_profiles (user_id) on delete cascade,
  card_id  uuid not null,
  position smallint not null check (position between 0 and 5),
  primary key (user_id, card_id),
  constraint public_profile_cards_position unique (user_id, position),
  -- Composite: only the user's own card. Deleting the card removes the row, so it leaves the page.
  constraint public_profile_cards_card
    foreign key (card_id, user_id) references public.cards (id, user_id) on delete cascade
);
comment on table public.public_profile_cards is
  'Cards the owner chose for the public page (at most 6, ordered). Owner-only. Presence is not enough: a card shows only while every claim is still publishable.';
alter table public.public_profile_cards enable row level security;

create or replace function public.public_profiles_guard()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  if tg_op = 'INSERT' or new.handle is distinct from old.handle then
    if exists (select 1 from public.reserved_handles r where r.handle = lower(new.handle)) then
      raise exception 'handle is reserved' using errcode = '23514';
    end if;
  end if;
  if tg_op = 'UPDATE' then
    if new.user_id <> old.user_id then
      raise exception 'user_id is immutable' using errcode = '23514';
    end if;
    if new.handle <> old.handle and old.published_at is not null then
      raise exception 'the handle cannot change while the profile is published'
        using errcode = '23514';
    end if;
    new.revision := old.revision + 1;
    new.updated_at := now();
    new.created_at := old.created_at;
  end if;
  return new;
end
$$;
revoke all on function public.public_profiles_guard() from public, anon, authenticated;
drop trigger if exists public_profiles_guard on public.public_profiles;
create trigger public_profiles_guard
  before insert or update on public.public_profiles
  for each row execute function public.public_profiles_guard();

-- ---- privileges and policies ----------------------------------------------------------------
revoke all on table public.public_profiles from public, anon, authenticated;
revoke all on table public.public_profile_cards from public, anon, authenticated;
grant select, insert, delete on table public.public_profiles to authenticated;
grant update (handle, published_at, show_display_name, show_introduction, show_interests,
              avatar_id) on table public.public_profiles to authenticated;
grant select, insert, delete on table public.public_profile_cards to authenticated;
grant all on table public.public_profiles, public.public_profile_cards to service_role;

drop policy if exists public_profiles_select_own on public.public_profiles;
create policy public_profiles_select_own on public.public_profiles
  for select to authenticated using (user_id = (select auth.uid()));
drop policy if exists public_profiles_insert_own on public.public_profiles;
create policy public_profiles_insert_own on public.public_profiles
  for insert to authenticated
  with check (user_id = (select auth.uid()) and published_at is null);
drop policy if exists public_profiles_update_own on public.public_profiles;
create policy public_profiles_update_own on public.public_profiles
  for update to authenticated
  using (user_id = (select auth.uid())) with check (user_id = (select auth.uid()));
drop policy if exists public_profiles_delete_own on public.public_profiles;
create policy public_profiles_delete_own on public.public_profiles
  for delete to authenticated using (user_id = (select auth.uid()));

drop policy if exists public_profile_cards_select_own on public.public_profile_cards;
create policy public_profile_cards_select_own on public.public_profile_cards
  for select to authenticated using (user_id = (select auth.uid()));
drop policy if exists public_profile_cards_insert_own on public.public_profile_cards;
create policy public_profile_cards_insert_own on public.public_profile_cards
  for insert to authenticated with check (user_id = (select auth.uid()));
drop policy if exists public_profile_cards_delete_own on public.public_profile_cards;
create policy public_profile_cards_delete_own on public.public_profile_cards
  for delete to authenticated using (user_id = (select auth.uid()));

-- ---- what may be shown: the single decision point -------------------------------------------
-- Attributes that qualify right now. Mirrors services/api/app/identity/rules.py
-- (PUBLIC_ELIGIBLE_SUPPORT): written by the user, or with at least one source that is not rejected.
-- A deleted source (null) or a rejected one does not count.
create or replace function public.public_profile_attributes(p_user_id uuid)
returns table (id uuid, category text, label text, value text, status text, visibility text,
               support text)
language sql
stable
security definer
set search_path = ''
as $$
  select a.id, a.category, a.label, a.value, a.status, a.visibility,
         case when a.origin = 'authored' then 'authored' else 'supported' end
    from public.identity_attributes a
   where a.user_id = p_user_id
     and a.visibility = 'public'
     and a.status in ('confirmed', 'edited')
     and (a.origin = 'authored'
          or exists (select 1
                       from public.identity_attribute_sources s
                       join public.discoveries d on d.id = s.discovery_id and d.user_id = s.user_id
                      where s.attribute_id = a.id and s.user_id = a.user_id
                        and d.status <> 'rejected'))
   order by a.category, a.label, a.id
$$;
revoke all on function public.public_profile_attributes(uuid) from public, anon, authenticated;

-- cfg: {show_display_name, show_introduction, show_interests, avatar_id, card_ids: [uuid...]}
create or replace function public.public_profile_build(p_user_id uuid, p_cfg jsonb)
returns jsonb
language plpgsql
stable
security definer
set search_path = ''
as $$
declare
  v_name text;
  v_intro text;
  v_interests text[];
  v_ids uuid[];
  v_attrs jsonb;
  v_cards jsonb := '[]'::jsonb;
  v_blocked jsonb := '[]'::jsonb;
  v_avatar uuid;
  v_wanted_avatar uuid := nullif(p_cfg ->> 'avatar_id', '')::uuid;
  v_found uuid[] := '{}';
  v_bad text[];
  r record;
  i uuid;
begin
  select p.display_name, p.introduction, p.interests
    into v_name, v_intro, v_interests
    from public.profiles p where p.user_id = p_user_id;

  select coalesce(array_agg(x.v::uuid order by x.n), '{}')
    into v_ids
    from jsonb_array_elements_text(coalesce(p_cfg -> 'card_ids', '[]'::jsonb))
         with ordinality as x(v, n);

  select coalesce(jsonb_agg(jsonb_build_object(
           'id', a.id, 'category', a.category, 'label', a.label, 'value', a.value,
           'status', a.status, 'visibility', a.visibility, 'support', a.support)), '[]'::jsonb)
    into v_attrs
    from public.public_profile_attributes(p_user_id) a;

  for r in
    select c.id, c.lens, rv.content, array_position(v_ids, c.id) as pos
      from public.cards c
      join public.card_revisions rv on rv.card_id = c.id and rv.revision = c.current_revision
     where c.user_id = p_user_id and c.id = any (v_ids)
     order by array_position(v_ids, c.id)
  loop
    v_found := v_found || r.id;
    select array_agg(cl.value ->> 'attribute_id')
      into v_bad
      from jsonb_array_elements(r.content -> 'claims') as cl(value)
     where not exists (
       select 1 from public.public_profile_attributes(p_user_id) a
        where a.id::text = cl.value ->> 'attribute_id'
          and a.label = cl.value ->> 'label'
          and a.value = cl.value ->> 'value');
    if v_bad is null then
      v_cards := v_cards || jsonb_build_array(jsonb_build_object(
        'id', r.id,
        'lens', r.lens,
        'title', r.content ->> 'title',
        'description', r.content ->> 'description',
        'claims', (select jsonb_agg(jsonb_build_object(
                     'category', cl.value ->> 'category', 'label', cl.value ->> 'label',
                     'value', cl.value ->> 'value', 'kind', cl.value ->> 'kind')
                   order by cl.ord)
                   from jsonb_array_elements(r.content -> 'claims') with ordinality as cl(value, ord)),
        'art', jsonb_build_object(
                 'palette', r.content #>> '{art,palette}', 'motif', r.content #>> '{art,motif}',
                 'composition', r.content #>> '{art,composition}', 'seed', r.content #>> '{art,seed}')
      ));
    else
      v_blocked := v_blocked || jsonb_build_array(jsonb_build_object(
        'id', r.id, 'reason', 'not_public', 'blocked', to_jsonb(v_bad)));
    end if;
  end loop;

  foreach i in array v_ids loop
    if not (i = any (v_found)) then
      v_blocked := v_blocked || jsonb_build_array(jsonb_build_object(
        'id', i, 'reason', 'not_found', 'blocked', '[]'::jsonb));
    end if;
  end loop;

  if v_wanted_avatar is not null then
    select a.id into v_avatar
      from public.avatars a
     where a.id = v_wanted_avatar and a.user_id = p_user_id
       and a.status = 'succeeded' and a.storage_path is not null;
  end if;

  return jsonb_build_object(
    'display_name', case when coalesce((p_cfg ->> 'show_display_name')::boolean, false)
                         then to_jsonb(v_name) else 'null'::jsonb end,
    'introduction', case when coalesce((p_cfg ->> 'show_introduction')::boolean, false)
                         then to_jsonb(v_intro) else 'null'::jsonb end,
    'interests', case when coalesce((p_cfg ->> 'show_interests')::boolean, false)
                      then to_jsonb(coalesce(v_interests, '{}')) else '[]'::jsonb end,
    'attributes', v_attrs,
    'cards', v_cards,
    'ineligible_cards', v_blocked,
    'avatar_id', v_avatar,
    'avatar_unavailable', (v_wanted_avatar is not null and v_avatar is null)
  );
end
$$;
revoke all on function public.public_profile_build(uuid, jsonb) from public, anon, authenticated;

-- ---- entry points ---------------------------------------------------------------------------
-- What a visitor receives. Null unless the handle is published. Never returns ids of attributes or
-- cards' claims, the user id, the avatar id, evidence or anything the builder does not select.
create or replace function public.public_profile_view(p_handle text)
returns jsonb
language plpgsql
stable
security definer
set search_path = ''
as $$
declare
  p record;
  built jsonb;
begin
  select * into p from public.public_profiles
   where handle = lower(p_handle) and published_at is not null;
  if not found then
    return null;
  end if;
  built := public.public_profile_build(p.user_id, jsonb_build_object(
    'show_display_name', p.show_display_name,
    'show_introduction', p.show_introduction,
    'show_interests', p.show_interests,
    'avatar_id', p.avatar_id,
    'card_ids', coalesce((select jsonb_agg(c.card_id order by c.position)
                            from public.public_profile_cards c where c.user_id = p.user_id),
                         '[]'::jsonb)));
  return jsonb_build_object(
    'handle', p.handle,
    'published_at', p.published_at,
    'display_name', built -> 'display_name',
    'introduction', built -> 'introduction',
    'interests', built -> 'interests',
    'attributes', built -> 'attributes',
    'cards', built -> 'cards',
    'has_avatar', (built ->> 'avatar_id') is not null
  );
end
$$;
revoke all on function public.public_profile_view(text) from public, anon, authenticated;
grant execute on function public.public_profile_view(text) to anon, authenticated, service_role;

-- The published avatar's private storage path, for the API to stream. Nothing else.
create or replace function public.public_profile_avatar(p_handle text)
returns table (storage_path text, mime text)
language sql
stable
security definer
set search_path = ''
as $$
  select a.storage_path, a.mime
    from public.public_profiles p
    join public.avatars a on a.id = p.avatar_id and a.user_id = p.user_id
   where p.handle = lower(p_handle) and p.published_at is not null
     and a.status = 'succeeded' and a.storage_path is not null
$$;
revoke all on function public.public_profile_avatar(text) from public, anon, authenticated;
grant execute on function public.public_profile_avatar(text) to anon, authenticated, service_role;

-- The owner's preview: the same builder, for the caller, with proposed choices.
create or replace function public.public_profile_preview(p_cfg jsonb)
returns jsonb
language plpgsql
stable
security definer
set search_path = ''
as $$
declare
  uid uuid := auth.uid();
begin
  if uid is null then
    raise exception 'not authenticated' using errcode = '28000';
  end if;
  return public.public_profile_build(uid, p_cfg)
         || jsonb_build_object(
              'handle', (select p.handle from public.public_profiles p where p.user_id = uid));
end
$$;
revoke all on function public.public_profile_preview(jsonb) from public, anon, authenticated;
grant execute on function public.public_profile_preview(jsonb) to authenticated, service_role;

-- ---- identity_erase(): now also deletes the public profile -----------------------------------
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
  -- Unpublish first: the public page disappears and the handle is released.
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
