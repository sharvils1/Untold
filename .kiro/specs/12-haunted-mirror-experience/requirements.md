# 12 Haunted Mirror experience (P0)

## Goal
The launch experience that wraps the identity journey in a themed, game-like flow with balanced gamification.

## Requirements
1. The journey SHALL be a guided flow: **Approach** (intro) → **Summon** (copy prompt per provider) → **Reflect** (paste) → **Reveal** (reconciled draft: consensus, unique, contradictions) → **Claim** (review/confirm) → **Express** (card) → **Share** (publish).
2. Each step SHALL be reachable only when its prerequisite has real data; blocked steps SHALL explain what is missing.
3. The Reveal animation SHALL run only on real reconciled data, be skippable, and respect `prefers-reduced-motion`.
4. The system SHALL track XP, level, achievements, collections and quests per user.
5. XP SHALL be awarded only for real state changes (first submission, additional provider, contradiction resolved, attribute confirmed, card created, profile published), each at most once per unique target. Awards are server-side.
6. Level = f(total XP) with a documented curve; level-ups show a toast.
7. Launch achievements (examples): "First Reflection", "Two Mirrors" (2 providers), "Peacemaker" (resolve a contradiction), "Claimed" (10 confirmed attributes), "Unveiled" (publish).
8. Collections SHALL group confirmed attributes by category with progress ("3 of 8 categories"), without pressuring users to add data.
9. Quests SHALL be a small fixed set tied to journey steps; progress is derived from stored state.
10. Gamification SHALL NOT reward disclosure volume (no XP for number of attributes made public or characters pasted).
11. Halloween theming SHALL come only from design tokens, copy and asset config.
12. Gamification surfaces SHALL be visible only to the owner unless the user chooses to show the level on their public card.

## Acceptance criteria
- Full journey is completable end to end with real data.
- XP cannot be farmed by repeating an action (tested).
- Theme swap by tokens changes the look without code changes outside `packages/ui` and copy files.
