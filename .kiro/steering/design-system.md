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
| `--bg` | near-black violet `#0B0713` |
| `--surface` | `#161022` |
| `--text` | `#F2ECFA` |
| `--muted` | `#A89BC0` |
| `--accent` | ectoplasm green `#7CFFB2` |
| `--accent-2` | ember orange `#FF8A3D` |
| `--danger` | `#FF5D73` |
| Radius | 12px cards, 999px pills |
| Display font | serif display for headings; sans (Inter) for body |

Verify contrast of every text/background pair before shipping a token change.

## Components (build only when a spec task needs them)
`MirrorFrame`, `PromptCopyBlock`, `PasteArea`, `AttributeChip` (shows status and visibility), `EvidenceDrawer`, `ConsensusBadge`, `ContradictionPair`, `IdentityCard`, `XPBar`, `AchievementToast`.

## Rules
- Visibility is always visible: any attribute shows a lock (private), people (connections) or globe (public) icon with a text label, never icon alone.
- AI-proposed content is labelled "Proposed by <provider>" until the user confirms.
- Motion: max 400ms for UI transitions; mirror reveal may run up to 1.5s and is skippable.
- Copy tone: warm, curious, a little spooky. No fear-mongering, no shaming.
