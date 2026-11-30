# Architecture overview

See `.kiro/steering/architecture.md` (authoritative). Summary: Next.js web app → FastAPI modular monolith → Supabase Postgres/Auth/Storage; OpenAI Images called only from the API.

```
paste → extraction → reconciliation → review → cards / profiles
                                         └── privacy.public_view (all non-owner reads)
```

Planned migrations: 0001 profiles, 0003 source_submissions, 0004 identity_drafts, 0005 identity, 0006 cards, 0007 generated_assets, 0008 avatar, 0009 publication, 0010 social, 0012 gamification.
