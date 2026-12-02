# 13 Judge experience and demo world: requirements

Goal: a judge can understand UNTOLD in a minute, pick one of six guided paths, and explore a working product that has people in it. Everything reuses existing screens and APIs.

## Requirements

1. **Landing.** A public page `/judges` states what UNTOLD is in one sentence, explains the identity-first idea, offers six paths and a clear way into the product. It works at 360 px and at desktop widths and uses only design tokens.
2. **Six paths.** `/judges/<slug>` for: `impossible-idea`, `haunted-experience`, `find-your-people`, `behind-the-mirror`, `simplicity-by-design`, `under-the-hood`. Each path is data (`apps/web/src/copy/judges.ts`), rendered by one template. Each step links to an existing screen, a public page or a repository file. No path invents a screen.
3. **Honesty.** The Kiro path states only what `docs/kiro-usage/README.md` records: used, configured, not used. Paths describe fictional people as fictional. They never name or imitate real judges.
4. **One judge account.** `judge@demo.untold.example`, handle `mirror_guest`, provisioned by `tools/demo/seed.py` through the public API only. It has completed onboarding, two labelled synthetic source submissions (ChatGPT, Claude), real review decisions, a real reconciliation run with group decisions, promoted identity attributes (private and public), cards, a published page, follows and connections, Circle membership and notifications.
5. **Synthetic content is marked.** Every evidence line of the synthetic replies says it is synthetic. The judge handle is in `DEMO_HANDLES`, so the "Demo profile" badge appears when `NEXT_PUBLIC_DEMO_SEEDED=1`.
6. **Demo world.** 17 community people plus the judge (18 profiles), each with a distinct name, introduction, interests, statements (at least one private) and card theme. Public and private Circles with coherent members. Follows, accepted connections, a few pending requests, notifications.
7. **Idempotent and safe.** Re-running the seed creates only what is missing. It never deletes anything unless `--reset` is passed, and `--reset` is accepted only when both the auth URL and the API URL are genuine loopback addresses. It touches only the exact demo identities. `--local` has the same URL rule. These checks are explicit exceptions, not `assert`, so they hold under `python -O`. It never writes to the database directly.
8. **Avatars.** Real generation only with `--avatar` (judge and a featured few) or `--avatar-all`. Everyone else shows the existing monogram, which does not claim to be AI art.
9. **Privacy.** No private attribute, evidence or raw synthetic reply appears in any public response for any seeded person. A test proves it.

## Out of scope

New migrations, new AI calls, messaging, feeds, gamification, six separate accounts.
