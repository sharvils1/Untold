# 12 Design

## Backend (`app/gamification`)
- Data (`0012_gamification.sql`): `xp_events(id, user_id, event_type, target_key, xp, created_at, unique(user_id, event_type, target_key))`, `achievements(user_id, key, unlocked_at, pk(user_id,key))`.
- Events are emitted by services (`extraction`, `review`, `cards`, `profiles`) via `gamification.record(user_id, event_type, target_key)`. The unique constraint makes awards idempotent.
- Level curve: `level = floor(sqrt(total_xp / 50)) + 1`.
- Achievements and quests are code-defined tables (`definitions.py`) evaluated from stored state; no hidden state.
- API: `GET /api/progress` → `{xp, level, next_level_xp, achievements[], quests[], collections[]}`.

## Frontend
- `apps/web/src/app/app/mirror/*` routes per step; a `JourneyStepper` derived from `GET /api/progress` + draft/identity state.
- Theme via `packages/ui/tokens` and `apps/web/src/copy/haunted.ts`.
- Reveal: CSS/Canvas fog + mirror shimmer, ≤1.5 s, skip button, reduced-motion fallback = instant fade.

## Testing
- Unit: level curve boundaries; achievement predicates.
- Property: for any sequence of events (with repeats), total XP equals the sum over unique `(event_type, target_key)`; level is monotonic in XP.
- Integration: event on real state change only; repeated action yields no XP.
- E2E: complete journey with fixtures through the UI and see Unveiled achievement.
- Accessibility: reduced-motion test with Playwright `reducedMotion: 'reduce'`.
