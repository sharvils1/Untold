-- 0002_profile_onboarding.sql
-- Onboarding fields on the owner-only profile: a short introduction, initial interests and the
-- time onboarding was completed. Re-runnable. 0001 is unchanged.
--
-- Privacy: these columns stay private (same RLS as 0001). Public exposure remains a separate,
-- allowlisted API path (specs 09 and 11). The allowed interest ids are a catalog kept in the API
-- (services/api/app/profiles/interests.py) so it can change without a migration; the database
-- enforces only the shape and size of the list.
-- ---------------------------------------------------------------------------------------------
create or replace function public.is_valid_introduction(intro text)
returns boolean
language sql
immutable
parallel safe
set search_path = ''
as $$
  select intro is not null
     and char_length(intro) between 1 and 280
     and intro = btrim(intro)
     and intro !~ '[[:cntrl:]]'
     and intro !~ '[\u00A0\u1680\u2000-\u200F\u2028-\u202F\u205F-\u206F\u3000\uFEFF]'
$$;
create or replace function public.are_valid_interests(ids text[])
returns boolean
language sql
immutable
parallel safe
set search_path = ''
as $$
  select ids is not null
     and cardinality(ids) <= 12
     and not exists (select 1 from unnest(ids) as i where i is null or i !~ '^[a-z][a-z0-9-]{1,31}$')
     and cardinality(ids) = (select count(distinct i) from unnest(ids) as i)
$$;
alter table public.profiles add column if not exists introduction text;
alter table public.profiles add column if not exists interests text[] not null default '{}';
alter table public.profiles add column if not exists onboarded_at timestamptz;
alter table public.profiles drop constraint if exists profiles_introduction_valid;
alter table public.profiles add constraint profiles_introduction_valid
  check (introduction is null or public.is_valid_introduction(introduction));
alter table public.profiles drop constraint if exists profiles_interests_valid;
alter table public.profiles add constraint profiles_interests_valid
  check (public.are_valid_interests(interests));
comment on column public.profiles.introduction is 'Optional one-line self introduction, 1-280 chars. Owner-only.';
comment on column public.profiles.interests is 'Initial interest ids chosen at onboarding (max 12, distinct). Catalog lives in the API.';
comment on column public.profiles.onboarded_at is 'Set once when the user first saves onboarding. NULL means onboarding is pending.';
-- Existing table-level SELECT for authenticated already covers the new columns. Extend the
-- column-level UPDATE grant to the user-editable onboarding fields only.
grant update (display_name, introduction, interests, onboarded_at) on table public.profiles to authenticated;
