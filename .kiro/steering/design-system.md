---
inclusion: fileMatch
fileMatchPattern: "{apps/web/**,packages/ui/**,packages/card-renderer/**}"
---

# UNTOLD: Design System

## Principles
- Identity-first: the person's identity card is the hero of every screen.
- The Haunted Mirror theme is a skin. It is expressed through tokens (color, texture, copy), so a later theme swap needs no component changes.
- Honest UI: every visible control works. Empty, loading and error states are designed, not omitted.
- Accessible: WCAG AA contrast, keyboard operable, visible focus, `prefers-reduced-motion` respected for all mirror and fog effects.

## Tokens (defined in `packages/ui/tokens`, consumed via Tailwind theme)
| Token | Launch (Haunted) value |
|---|---|
| `--bg` | midnight navy `#0A1020` (`--bg-deep` `#060A15`) |
| `--surface` | navy `#111A33`; `--surface-raised` deep purple `#1B1538` |
| `--text` | parchment `#F3EEE2` |
| `--muted` | `#AAA6C4` |
| `--accent` | antique gold `#C9A45C` (`--accent-strong` `#DDBB75`, `--on-accent` `#0A1020`) |
| `--accent-2` | burnt orange `#E0702A` |
| `--purple` / `--purple-soft` | `#3B2475` / `#8F78D6` (atmosphere, decoration only) |
| `--border` / `--border-strong` | `#3A3566` (decorative) / `#7B70B8` (control outlines, at least 3:1) |
| `--danger` | `#FF7088` |
| Radius | 12px cards, 999px pills |
| Display font | Fraunces (serif) for headings; Inter for body |

Source of truth: `packages/ui/src/styles/tokens.css`. `tokens.test.ts` fails if any text/background pair drops below 4.5:1, or if components contain a hard-coded colour.
Verify contrast of every text/background pair before shipping a token change.

## Components (build only when a spec task needs them)
`MirrorFrame`, `PromptCopyBlock`, `PasteArea`, `AttributeChip` (shows status and visibility), `EvidenceDrawer`, `ConsensusBadge`, `ContradictionPair`, `IdentityCard`, `XPBar`, `AchievementToast`.

## Rules
- Visibility is always visible: any attribute shows a lock (private), people (connections) or globe (public) icon with a text label, never icon alone.
- AI-proposed content is labelled "Proposed by <provider>" until the user confirms.
- Motion: max 400ms for UI transitions; mirror reveal may run up to 1.5s and is skippable.
- Copy tone: warm, curious, a little spooky. No fear-mongering, no shaming.
