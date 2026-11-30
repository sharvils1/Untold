-- 0006_extraction_deletion.sql
-- Owner-controlled deletion of an import (spec 03, task 3.8). Re-runnable. Requires 0003 and 0005.
--
-- Decision: HARD deletion. Deleting an extraction request removes, in the same statement, every
-- source submission (chunk) and every discovery of that extraction, through the existing
-- `on delete cascade` foreign keys:
--   extraction_requests -> source_submissions -> discoveries
-- Nothing is kept as a tombstone, so no pasted content, evidence or user edit survives. A deleted
-- extraction_id is never reissued, and because its request row is gone, pasting an old reply for it
-- fails with `unknown_extraction` rather than silently recreating the import.
--
-- Privilege model: `authenticated` may delete only extraction_requests rows it owns (RLS). It still
-- has no DELETE on source_submissions or discoveries, so a single chunk or a single discovery
-- cannot be removed on its own and a request cannot be left behind empty by partial deletion.
-- Foreign-key cascades run as the table owner, so they need no privilege on the child tables.
-- ---------------------------------------------------------------------------------------------
grant delete on table public.extraction_requests to authenticated;
drop policy if exists extraction_requests_delete_own on public.extraction_requests;
create policy extraction_requests_delete_own on public.extraction_requests
  for delete to authenticated using (user_id = (select auth.uid()));
