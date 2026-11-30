# Bundled fonts

Loaded with `next/font/local` in `src/app/layout.tsx`. Nothing is downloaded at build or run time.

| File                               | Family                                              | Source                                | Licence                         |
| ---------------------------------- | --------------------------------------------------- | ------------------------------------- | ------------------------------- |
| `fraunces-latin-wght-normal.woff2` | Fraunces (variable weight 100 to 900, Latin subset) | `@fontsource-variable/fraunces` 5.3.0 | SIL OFL 1.1, `Fraunces-OFL.txt` |
| `inter-latin-wght-normal.woff2`    | Inter (variable weight 100 to 900, Latin subset)    | `@fontsource-variable/inter` 5.3.0    | SIL OFL 1.1, `Inter-OFL.txt`    |

Fallback stacks are declared in `layout.tsx` (serif: Iowan Old Style, Palatino Linotype, Georgia; sans: system UI), and Next generates metric-adjusted fallbacks to limit layout shift.

Only the Latin subset is bundled. Text outside Latin (for example Cyrillic or Vietnamese names) renders in the fallback font. Add the matching subset file here if that is needed.
