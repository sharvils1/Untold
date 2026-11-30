---
inclusion: always
---

# UNTOLD: Product

**Tagline:** Discover yourself. Express yourself. Find your people.

UNTOLD is an identity-first social platform. People build a dynamic, evidence-backed identity from what their AI assistants already know about them, review and correct it, express it as a generated identity card, and find others through who they are.

## Locked decisions (do not reopen without a technical reason and user approval)

| Area | Decision |
|---|---|
| Launch experience | The Haunted Mirror |
| Social model | Identity-first |
| AI role | User-controlled copilot. AI proposes, the user decides. |
| Gamification | Balanced: XP, levels, achievements, collections, quests |
| Identity | Dynamic, evidence-backed, user-controlled |
| Ingestion | Structured copy/paste extraction (no provider API integration) |
| Multiple AI perspectives | Supported |
| Reconciliation | Keep consensus, unique observations and genuine contradictions |
| Identity cards | Dynamically generated |
| Image generation | OpenAI API via the backend only |
| Architecture | Modular monolith |
| Halloween | Launch theme, not the permanent identity. Theme lives in design tokens and copy, never in domain code. |

## The identity journey (the priority)

Haunted Mirror intro → copy extraction prompt → paste AI output (1..n providers) → validate → reconcile → user review/correct → identity card → publish public profile (user-chosen fields only) → social discovery.

## Product rules

- Never fabricate AI output, API results, or user data. If a step has no real data, show an honest empty or error state.
- Every identity attribute carries evidence (source provider, quote or rationale) and a user status: `proposed`, `confirmed`, `edited`, `rejected`.
- Nothing is public until the user explicitly makes it public. Default visibility is `private`.
- No non-functional controls in the UI. If a feature is not built, the control is not rendered.
- Gamification rewards expression and review, never volume of personal data disclosed.
- Hackathon scope: a complete end-to-end identity journey beats breadth.

## Priorities

- **P0 (journey):** specs 01, 02, 03, 04, 05, 11 (core visibility), 12
- **P1:** specs 06, 07, 09
- **P2:** specs 08, 10
