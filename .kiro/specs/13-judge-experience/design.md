# 13 Design

## Web
- `src/copy/judges.ts`: typed data for the six paths (slug, title, lens, pitch, steps with `href` and `kind: "app" | "public" | "repo"`, "notice" bullets). One place to edit.
- `src/app/judges/page.tsx`: landing. Hero, six path cards, enter-the-product button. Server component.
- `src/app/judges/[slug]/page.tsx`: one template, `generateStaticParams` from the data, `notFound()` otherwise.
- Footer gets a "Judge guide" link; the signed-out nav gets "For judges". The proxy matcher does not cover `/judges`, so it is public.
- Repo links use `https://github.com/sharvils1/Untold/blob/main/<path>`; a test checks every linked repo path exists on disk.
- The live API link is shown only when `NEXT_PUBLIC_API_BASE_URL` is set.

## Seed (`tools/demo/`)
- `people.py`: the community, the judge, Circles and the social graph as data. `DEMO_HANDLES` in the web app must equal the handles here (existing test, repointed).
- `judge_replies.py`: builds the two synthetic replies for an `extraction_id` and provider. Evidence text always starts "Synthetic demo evidence".
- `seed.py`: existing flow, extended. Per account: sign in, create if missing, build via API. Social phase is per edge and idempotent: follows and connects are idempotent in the database; Circles are matched by owner and name; joins are idempotent.
- Judge journey (only when the judge has fewer than two imports): prompt, import, review decisions (confirm, edit, reject), reconcile, group decisions, promote, make some public, cards, avatar (optional), publish.
- Rate limits are respected by spreading edges across actors (connect 10/h, follow 30/h, join 20/h, circle create 3/h).

## Honesty
Local runs use the fake image provider; the docs already say so. Production avatars are real only when generated with a real key.
