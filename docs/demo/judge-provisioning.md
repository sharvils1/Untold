# Judge account and demo world: provisioning

Everything is created through the public API by `tools/demo/seed.py`. Nothing touches the database directly. All people are fictional. The seed only ever creates or deletes accounts whose email ends in `@demo.untold.example`.

## What gets created

| Item | Detail |
|---|---|
| Community | 17 fictional people (the original Mira Vale, Oren Hale and Juniper Ash plus 14 new), each with an introduction, interests, statements (most with one private) and cards. First card has its own palette and motif, set through the normal card edit |
| Judge account | `judge@demo.untold.example`, `/u/mirror_guest`, display name "Mirror Guest" |
| Judge identity | Two synthetic source submissions (ChatGPT, Claude) imported through the real import endpoint. Review decisions: confirm, edit (two), reject (one). A real reconciliation run: 4 agreements, 1 variation, 1 contradiction (resolved by the guest in their own words), 3 single-source statements, one deferred. Promoted statements, some public and some private. Cards. A published page |
| Social | 37 follows, 15 connections (several pending), 6 Circles (4 public, 2 private) with approved members and a few waiting requests. The judge follows, is followed, owns "The Lamplit Study" with 2 requests to answer, is in "Lantern Readers" and has asked to join "Sound After Dark". Notifications come from these real actions |
| Avatars | Only with `--avatar` (the judge and three featured people: Thea, Ezra, Sable; Mira already exists in production) or `--avatar-all`. Everyone else shows the app's monogram, which does not claim to be AI art |

The synthetic replies say so in every evidence line ("Synthetic demo evidence ... Not from a real AI conversation."). After promotion nothing in the identity marks them, so say so when you present them.

## What the judge pages need from the seed

The public judge demo (`/judges/demo/*`) shows people only if they are seeded and published on the server the web app points at. Run the seed first; before that the pages say plainly that the demo world is not there yet. The reconciliation replay needs no seed (it is a generated file), but `verify.py` checks it against the live judge account. Portraits appear only if the seed ran with `--avatar` (not approved for production yet). Without them the gallery says so and people show monograms.

## Safety properties

- Idempotent. An account that exists and is published is left alone. Follows and connections are idempotent in the database. Circles are matched by owner and name. Joins are idempotent. Run it twice and nothing changes.
- No deletion at all on a hosted project. `--reset` is accepted only when both the auth URL and the API URL are genuine loopback addresses (`localhost`, `127.0.0.1`, `::1`; user info, backslashes, whitespace and look-alike hosts such as `localhost.evil.com` are rejected). Even then it deletes only the 18 demo accounts, by exact email, through the real account-deletion endpoint. These checks are explicit exceptions, so they also hold under `python -O`.
- No migrations, no production configuration changes.
- A refusal from the API (cooldown, rate limit) on a social edge is reported and skipped. A failure while building a person stops the run. If a person is half built on a hosted project, sign in as that demo account, delete it from Account, and run the seed again. On a local stack, run again with `--reset`.
- Edges are spread across actors so no one hits the per-hour limits (connect 10, follow 30, join 20, Circle create 3).

## Commands

```
cd services/api
uv run python ../../tools/demo/seed.py --plan       # print the plan, contact nothing
uv run python ../../tools/demo/seed.py --local ...  # local stack only: both URLs must be loopback
uv run python ../../tools/demo/verify.py ...        # read-only checks after seeding
```

### Local (throwaway database, fake image provider)

```
cd services/api
$env:UNTOLD_DEMO_SEED = "1"
uv run python ../../tests/e2e/stack.py        # wait for "DEMO READY"
```

Then build the web app as in `README.md` with `NEXT_PUBLIC_DEMO_SEEDED=1` and `NEXT_PUBLIC_PLACEHOLDER_AVATARS=1`. Sign in as `judge@demo.untold.example` with `demo-passw0rd-untold`. Avatars here are drawn gradients from the fake provider and are labelled as placeholders.

Verify (stack running):

```
uv run python ../../tools/demo/verify.py --local --auth-url http://127.0.0.1:54421 --anon-key local-test-anon-key --api-url http://127.0.0.1:8010
```

## Production procedure (do not run until approved)

1. Back up: take a Supabase backup or note the point-in-time restore window. The seed adds data and deletes nothing, but a backup costs nothing.
2. Run `seed.py --plan` and read it.
3. Set the environment in your shell only (never commit): `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `API_URL` (the Render API), and `DEMO_PASSWORD`. It must be new: at least 16 characters and not the local demo password. The seed refuses to run against a non-local auth URL with the published local password, and refuses `--local` or `--reset` unless both the auth URL and the API URL are loopback addresses. Share it with judges privately.
4. Avatars are **not approved**. Run without `--avatar` and `--avatar-all`: no image request is made, and everyone shows the monogram. The judge's avatar is then made by hand in the Studio (which shows exactly what will be sent first) once approved.
5. Run `uv run python ../../tools/demo/seed.py`. `--reset` is refused for any non-local URL. Existing Mira, Oren and Juniper are left unchanged and only gain the new relationships.
6. Run `verify.py` with the same environment (it also needs `--auth-url`, `--anon-key`, `--api-url`).
7. In Vercel set `NEXT_PUBLIC_DEMO_SEEDED=1` (and leave `NEXT_PUBLIC_PLACEHOLDER_AVATARS` unset), then redeploy so the "Demo profile" labels appear. These are public build-time flags.
8. Check `/judges`, sign in as the judge, open `/u/mirror_guest` in a private window.

Avatar generation runs real, paid image requests. Only `--avatar` (four new on production) and `--avatar-all` (up to fifteen) make them. Neither is approved yet.

## Remaining manual steps

- Choose and share the demo password privately. It is not in the repository.
- Set `NEXT_PUBLIC_DEMO_SEEDED=1` and redeploy the web app after seeding.
- Decide on avatars: approve `--avatar` (four images) or create the judge's avatar by hand in the Studio.
- The Kiro path states what `docs/kiro-usage/README.md` records. If you record new hook or agent runs, update both.
