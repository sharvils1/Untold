-- TEST-ONLY emulation of the parts of Supabase that migrations depend on.
-- This is NOT Supabase. It mirrors: roles anon/authenticated/service_role (service_role bypasses RLS),
-- schema auth with auth.users and auth.uid() (same definition as Supabase), and Supabase's default
-- privileges that grant new public tables to the three API roles.
-- Real-Supabase verification is tracked separately (see docs/kiro-usage/task-1.4-evidence.md).

do $$
begin
  if not exists (select from pg_roles where rolname = 'anon') then
    create role anon nologin noinherit;
  end if;
  if not exists (select from pg_roles where rolname = 'authenticated') then
    create role authenticated nologin noinherit;
  end if;
  if not exists (select from pg_roles where rolname = 'service_role') then
    create role service_role nologin noinherit bypassrls;
  end if;
end
$$;

-- A restricted LOGIN role for the API's connection pool. It owns nothing, has no table privileges
-- of its own, and may switch only to `authenticated`. (Supabase's `authenticator` role is also a
-- member of service_role; the API deliberately uses a narrower role. See database/README.md.)
do $$
begin
  if not exists (select from pg_roles where rolname = 'app_login') then
    create role app_login login noinherit;
  end if;
end
$$;
grant authenticated to app_login;
-- Public profile reads (spec 09) run as anon: no table privileges, only allowlisted functions.
grant anon to app_login;

create schema if not exists auth;
grant usage on schema auth to anon, authenticated, service_role;
grant usage on schema public to anon, authenticated, service_role;

create table if not exists auth.users (
  id                 uuid primary key default gen_random_uuid(),
  email              text unique,
  raw_app_meta_data  jsonb,
  raw_user_meta_data jsonb,
  created_at         timestamptz default now()
);

create or replace function auth.uid()
returns uuid
language sql
stable
as $$
  select coalesce(
    nullif(current_setting('request.jwt.claim.sub', true), ''),
    (nullif(current_setting('request.jwt.claims', true), '')::jsonb ->> 'sub')
  )::uuid
$$;
grant execute on function auth.uid() to anon, authenticated, service_role;

alter default privileges in schema public grant all on tables to anon, authenticated, service_role;
