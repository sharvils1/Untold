---
inclusion: always
---

# UNTOLD: Privacy

Identity data is sensitive. These rules are mandatory and override convenience.

## Visibility model
Every identity attribute has `visibility`: `private` (default), `connections`, or `public`. Only the owner changes it. Rejected attributes are never visible to anyone but the owner, and only in review history.

## Rules
1. **Private by default.** New attributes, cards and profiles start `private`. Publishing is an explicit user action naming what becomes visible.
2. **Allowlist serialization.** Public and connection views are built by an allowlist serializer that copies only fields whose visibility permits it. Never serialize the full identity and strip fields afterwards.
3. **Evidence stays private.** Raw pasted AI output, quotes and per-provider evidence are owner-only, even when the attribute itself is public.
4. **Server-side enforcement.** Visibility is checked in the API and by Postgres RLS. Client-side hiding is not a control.
5. **Least data to OpenAI.** Image prompts are built from user-approved, user-chosen attributes only. Never send raw pasted output, email, or real name. Tell the user what will be sent before sending.
6. **Secrets on the backend.** `OPENAI_API_KEY` and the Supabase service role key never reach the browser, logs, or the repo.
7. **No sensitive inference.** Do not extract or display health, sexual orientation, religion, political affiliation, ethnicity, immigration status or precise location. The extraction prompt forbids them and the validator drops them (`sensitive_category` filter).
8. **User control.** The user can edit, hide, or delete any attribute, and delete all data and generated images. Deletion removes storage objects too.
9. **Logging.** Log ids and event names, not content. No identity content in analytics.
10. **Images.** Generated images are stored under the owner's id; public URLs exist only after publish.

## Review checklist for any PR touching identity data
- Does a public/connection response use the allowlist serializer?
- Is there a test proving a `private` attribute does not appear in the public response?
- Does any new log line contain identity content?
- Does any new outbound call (OpenAI) send more than the approved fields?
