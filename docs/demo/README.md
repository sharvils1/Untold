# Demo and judge guide

The judge guide lives in the app at `/judges` (six guided paths over the real product). The demo world is 17 fictional people plus one guest account for judges, defined in `tools/demo/people.py`. How to provision it, safely and repeatably, is in [`judge-provisioning.md`](judge-provisioning.md). The older notes below still describe the three original people, who are part of that world.

The guided paths work **without an account**. They open a public, read-only demo under `/judges/demo/` (Discoveries, a reconciliation replay, card showcase, avatar gallery, demo profiles). Those pages read only the API's public profile endpoint for the fictional handles, and the replay comes from `judge-demo.generated.json`, made by `tools/demo/export_judge_demo.py` from the seeded synthetic replies. After changing `judge_replies.py` or `people.py`, run `cd services/api && uv run python ../../tools/demo/export_judge_demo.py`. A pytest check fails if the file is stale. `pnpm e2e:judges` tests the demo against a seeded local stack.

Judges do not need any AI account. UNTOLD never connects to ChatGPT, Claude or Gemini: the user copies a prompt into an assistant and pastes the reply back. For the demo there is a synthetic reply generator, and three fictional people are seeded so the social features have someone to find.

## What is real and what is not

| Content | Source |
|---|---|
| Mira Vale, Oren Hale, Juniper Ash | **Fictional demo people** written for UNTOLD (`tools/demo/seed.py`). Every introduction starts with "Demo account." No real person, no real conversation |
| Their statements | Written through the "Write your own" API, so they show as written by the user, not as AI discoveries |
| Their identity cards | Real output of the deterministic card generator, from those statements |
| Mira's avatar | Only if the seed ran with `--avatar` and the API had image generation. With a real OpenAI key it is a genuine generation. **On the local stack it is a gradient drawn by the fake test provider, not AI art** |
| A pasted reply made with `tools/demo/sample_reply.py` | **Synthetic.** Every evidence line says "Synthetic demo evidence. Not from a real AI conversation." |
| A reply you paste from your own assistant | Genuine |

Never present seeded or synthetic content as AI output.

## How demo content is labelled in the product

Labels are off by default, so a real user is never marked. They are build-time public flags (rebuild the web app after changing them):

| Flag | Set it when | Effect |
|---|---|---|
| `NEXT_PUBLIC_DEMO_SEEDED=1` | the demo seed was run on this deployment | A small "Demo profile" badge next to every person in `tools/demo/people.py` in Discover, People and Circles, and a note on their public pages saying the person is fictional |
| `NEXT_PUBLIC_PLACEHOLDER_AVATARS=1` | the API uses the fake test provider (the local stack only) | A line under every avatar on public pages saying it is a placeholder, not AI-generated, and the same notice in the avatar Studio |

On a hosted deployment with a real OpenAI key, set only `NEXT_PUBLIC_DEMO_SEEDED=1`. The handles that get the label are fixed in `apps/web/src/lib/demo.ts` and a test keeps that list equal to the seed. Synthetic pasted replies are marked in their own evidence text ("Synthetic demo evidence. Not from a real AI conversation."), which is shown on the review screen. Nothing marks a synthetic reply once its statements are added to someone's identity, so say so when you demo it.

## Demo accounts

| Person | Email | Public page | Notes |
|---|---|---|---|
| Mira Vale | `mira@demo.untold.example` | `/u/mira_vale` | Owns the Circle "Lantern Readers". One statement ("Private worry") is private and must never appear publicly |
| Oren Hale | `oren@demo.untold.example` | `/u/oren_hale` | Connected with Mira, member of the Circle, follows Mira |
| Juniper Ash | `juniper@demo.untold.example` | `/u/juniper_ash` | Follows Mira, has a pending connection request to Mira, member of the Circle |

Password: on the local stack `demo-passw0rd-untold`. On a hosted deployment, whatever `DEMO_PASSWORD` was set when seeding (share it with judges privately, not in the repo).

## Run the demo locally (no accounts, no keys)

Needs the tools from the main README (Node, pnpm, uv, PostgreSQL binaries).

```
# terminal 1: database, Auth test double, API and fake AI on 127.0.0.1, then the demo seed
cd services/api
$env:UNTOLD_DEMO_SEED = "1"            # PowerShell; use UNTOLD_DEMO_SEED=1 in bash
uv run python ../../tests/e2e/stack.py # wait for "DEMO READY"

# terminal 2: the web app against that stack
$env:NEXT_PUBLIC_SUPABASE_URL = "http://127.0.0.1:54421"
$env:NEXT_PUBLIC_SUPABASE_ANON_KEY = "local-test-anon-key"
$env:NEXT_PUBLIC_API_BASE_URL = "http://127.0.0.1:8010"
$env:NEXT_PUBLIC_DEMO_SEEDED = "1"             # labels the fictional people
$env:NEXT_PUBLIC_PLACEHOLDER_AVATARS = "1"     # labels avatars as test placeholders
pnpm --filter web build
pnpm --filter web exec next start -p 3010 -H 127.0.0.1
```

Open `http://127.0.0.1:3010`. Do not leave `UNTOLD_DEMO_SEED` set when you run `pnpm e2e`: the social browser test expects an empty Discover page.

## Reset

- **Local:** stop the stack (Ctrl+C). The database is throwaway, so the next start is clean and is seeded again.
- **Hosted:** `--reset` is refused. The seed rejects `--reset` (and `--local`) unless both the auth URL and the API URL are genuine loopback addresses, whatever the password. To remove a demo account from a hosted project, sign in as that account and use Account, Delete my account, then run the seed again without `--reset`. Without `--reset` the seed leaves existing demo accounts alone and only fills in what is missing.

## Judge testing instructions

1. **Visitor view.** In a private window, open `/u/mira_vale`. You see her chosen statements, cards and (if generated) avatar. "Private worry" is not there. Open `/u/nobody_here`: a real 404.
2. **The journey as a new user.** Sign up with any email (locally anything works; hosted, a real inbox if confirmation is on). Complete onboarding.
3. **Summon.** Pick an assistant, copy the prompt. Either paste it into your own assistant, or make a synthetic reply: save the prompt to `prompt.txt` and run `cd services/api && uv run python ../../tools/demo/sample_reply.py prompt.txt`. Paste the printed JSON on the import page.
4. **Review.** Confirm, edit or reject the discoveries.
5. **Compare (optional).** Repeat with a second assistant, using `sample_reply.py prompt2.txt --variant 2` for a different synthetic reply, then open Reconcile to see agreement, unique observations and contradictions.
6. **Identity.** Add statements to your identity, write one yourself, make one public (you are asked to confirm).
7. **Studio.** Generate cards. If the deployment has an OpenAI key, try "Ask the mirror" (AI wording) and an avatar. You see exactly what will be sent first. Without a key the Studio says plainly that AI wording and avatars are not set up on this server, and offers no button for them.
8. **Publish.** Claim a handle, choose what to show, preview, confirm. Open your page in a private window.
9. **Social.** Discover shows Mira, Oren and Juniper with a reason for each. Follow, request a connection, join "Lantern Readers". Sign in as Mira in another browser to accept.
10. **Leave.** Your reflection, Account: delete your account (type `DELETE MY ACCOUNT`). Your public page becomes a 404 and you can no longer sign in.

## Three-minute demo outline

| Time | Show | Say |
|---|---|---|
| 0:00 to 0:20 | Home page, Haunted Mirror | "Your AI assistants already know a lot about you. UNTOLD lets you see it, correct it and decide what to show." |
| 0:20 to 0:50 | Summon, copy prompt, paste a reply | "No account connections. You copy a prompt, paste the answer. The backend validates it against one JSON Schema and drops sensitive categories." Say if the reply is synthetic. |
| 0:50 to 1:20 | Review, then Reconcile with two sources | "AI proposes, you decide. Where assistants agree, where only one noticed something, and where they contradict each other." |
| 1:20 to 1:50 | Identity, make one statement public; Studio cards | "Everything starts private. Cards are rendered deterministically from what you confirmed. The image model never writes your identity text." |
| 1:50 to 2:20 | Publish preview, then `/u/<handle>` in a private window | "You see exactly what visitors see before you publish. The public page is built by an allowlist, and evidence never leaves your account." |
| 2:20 to 2:45 | Discover, a Circle, a connection | "You find people through who they are, with a readable reason for every match." |
| 2:45 to 3:00 | Account deletion, then the 404 | "And you can leave with everything. Built spec-first with Kiro." |

If OpenAI is not configured for the recording, skip "Ask the mirror" and the avatar, or say on screen that the avatar is the local test placeholder.
