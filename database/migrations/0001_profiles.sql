-- 0001_profiles.sql
-- Owner-only user profiles, created automatically at signup.
-- Re-runnable: every statement is idempotent. Requires Supabase's `auth` schema (auth.users, auth.uid())
-- and the roles anon, authenticated, service_role.
--
-- Privacy: profiles are private. anon has no access. authenticated can read and update only its own
-- row, and only display_name. Public profile exposure is a separate, allowlisted API path (spec 09/11).

-- ---------------------------------------------------------------------------------------------
-- Display name rules: 1-40 characters, no leading/trailing space, no control characters, and no
-- invisible, bidirectional-override or non-ASCII space characters (spoofing).
-- ---------------------------------------------------------------------------------------------
create or replace function public.is_valid_display_name(name text)
returns boolean
language sql
immutable
parallel safe
set search_path = ''
as $$
  select name is not null
     and char_length(name) between 1 and 40
     and name = btrim(name)
     and name !~ '[[:cntrl:]]'
     and name !~ '[\u00A0\u1680\u2000-\u200F\u2028-\u202F\u205F-\u206F\u3000\uFEFF]'
$$;

-- Reads the single approved signup metadata field (`display_name`). Anything else is ignored.
-- Returns NULL for missing, non-string or invalid values so that signup never fails on user input.
create or replace function public.profile_display_name_from_metadata(meta jsonb)
returns text
language sql
immutable
parallel safe
set search_path = ''
as $$
  select case
    when jsonb_typeof(meta -> 'display_name') = 'string'
     and public.is_valid_display_name(btrim(meta ->> 'display_name'))
    then btrim(meta ->> 'display_name')
  end
$$;

-- ---------------------------------------------------------------------------------------------
-- Table
-- ---------------------------------------------------------------------------------------------
create table if not exists public.profiles (
  user_id      uuid primary key references auth.users (id) on delete cascade,
  display_name text constraint profiles_display_name_valid
                 check (display_name is null or public.is_valid_display_name(display_name)),
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now()
);

comment on table public.profiles is
  'Private per-user profile. Owner-only via RLS. Never exposed publicly except through the API allowlist serializer.';
comment on column public.profiles.user_id is 'Owner. Equals auth.users.id. Immutable.';
comment on column public.profiles.display_name is 'Optional, user-editable. Validated by is_valid_display_name().';

alter table public.profiles enable row level security;

-- ---------------------------------------------------------------------------------------------
-- updated_at maintenance and immutability of ownership, for every role including service_role
-- ---------------------------------------------------------------------------------------------
create or replace function public.profiles_before_update()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  if new.user_id is distinct from old.user_id then
    raise exception 'profiles.user_id is immutable' using errcode = '23514';
  end if;
  if new.created_at is distinct from old.created_at then
    raise exception 'profiles.created_at is immutable' using errcode = '23514';
  end if;
  new.updated_at := now();
  return new;
end
$$;

drop trigger if exists profiles_before_update on public.profiles;
create trigger profiles_before_update
  before update on public.profiles
  for each row execute function public.profiles_before_update();

-- ---------------------------------------------------------------------------------------------
-- Privileges: service-role access is separate from ordinary authenticated access.
-- Supabase grants new public tables to anon/authenticated/service_role by default, so revoke first.
-- ---------------------------------------------------------------------------------------------
revoke all on table public.profiles from public, anon, authenticated;
revoke all (user_id, display_name, created_at, updated_at) on public.profiles from anon, authenticated;

grant select on table public.profiles to authenticated;
grant update (display_name) on table public.profiles to authenticated;  -- the only user-editable column
grant all on table public.profiles to service_role;

-- ---------------------------------------------------------------------------------------------
-- RLS policies (authenticated only; there are no insert/delete policies, so those are denied)
-- ---------------------------------------------------------------------------------------------
drop policy if exists profiles_select_own on public.profiles;
create policy profiles_select_own on public.profiles
  for select to authenticated
  using (user_id = (select auth.uid()));

drop policy if exists profiles_update_own on public.profiles;
create policy profiles_update_own on public.profiles
  for update to authenticated
  using (user_id = (select auth.uid()))
  with check (user_id = (select auth.uid()));

-- ---------------------------------------------------------------------------------------------
-- Signup trigger: create the profile when an auth user is created.
-- SECURITY DEFINER with an empty search_path; ON CONFLICT DO NOTHING makes repeated or duplicate
-- invocation harmless. Only metadata `display_name` is read (never app metadata or other keys).
-- ---------------------------------------------------------------------------------------------
create or replace function public.handle_new_user()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  insert into public.profiles (user_id, display_name)
  values (new.id, public.profile_display_name_from_metadata(new.raw_user_meta_data))
  on conflict (user_id) do nothing;
  return new;
end
$$;

revoke all on function public.handle_new_user() from public, anon, authenticated;

drop trigger if exists on_auth_user_created on auth.users;
create trigger on_auth_user_created
  after insert on auth.users
  for each row execute function public.handle_new_user();

-- Backfill users that existed before this migration (no-op when re-run).
insert into public.profiles (user_id, display_name)
select id, public.profile_display_name_from_metadata(raw_user_meta_data)
from auth.users
on conflict (user_id) do nothing;
