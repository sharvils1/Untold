# Task 1.6 evidence: frontend foundation

Environment: Windows, PowerShell, Node 22.18.0, pnpm 10.15.0.

## Verification level

Typecheck, lint, format, unit/component tests and the production build all ran and passed. The production server was also started and four routes were requested over HTTP. **Not done:** no browser was used, so layouts at real viewport sizes, focus rings, the mobile menu in a real browser, and motion have **not been checked visually**. There is no Playwright test yet (E2E starts at task 1.7). Real Supabase integration is still outstanding (tasks 1.4 and 1.5), and no part of this task touches it.

## What was built

- Workspace: root `package.json`, `pnpm-workspace.yaml`, `.npmrc`, Prettier config, committed `pnpm-lock.yaml`.
- `packages/ui` (`@untold/ui`, consumed as TypeScript source):
  - `styles/tokens.css`: the only place colours, radii and font stacks are defined. A Tailwind v4 `@theme inline` block maps them to utilities such as `bg-surface` and `text-accent`.
  - `styles/effects.css`: fog drift, mirror glint, rise-in and spinner. All are CSS-only and switched off under `prefers-reduced-motion`.
  - Components: `Heading`, `Text`, `Eyebrow`, `Button`, `ButtonLink`, `Input`, `Card`, `Container`, `Section`, `Stack`, `LoadingState`, `ErrorState`, `EmptyState`, `MirrorFrame`, `IdentityCardFrame`, `AppShell`, `ResponsiveNav`.
- `apps/web` (Next.js App Router, React, strict TypeScript, Tailwind v4):
  - Routes: `/` (Haunted Mirror landing), `/design` (static component reference, `noindex`), plus `not-found`, `error` and `loading` boundaries.
  - Launch-theme copy is isolated in `src/copy/haunted.ts`.
  - Fonts: Fraunces (display) and Inter (body) through `next/font/google`.

## Decisions worth reviewing

1. **Palette.** The old steering table (near-black violet, ectoplasm green) conflicted with the requested navy, purple, gold and burnt orange. I followed the task and updated `.kiro/steering/design-system.md` to match.
2. **The landing CTA is an in-page anchor** ("See how the mirror works" scrolls to the journey). Sign-in does not exist yet, so a button to `/sign-in` would be non-functional. Task 1.8 adds "Enter the mirror".
3. **No fabricated identity data.** The identity card on the landing page and `/design` is an empty-state frame ("No card yet"). `IdentityCardFrame` lays out slots only. Deterministic card text and stats belong to `card-renderer` (spec 06).
4. **No auth, API calls, Supabase client or middleware.** Those are task 1.7.
5. **Navigation lists three links** (The mirror, The journey, Design reference), all of which work. The design reference page is public and unindexed. Remove its nav entry if you prefer it hidden in production.
6. **Fonts need network at build time.** `next/font/google` downloads and self-hosts the fonts during `next build`. An offline CI build would fail. Switching to `@fontsource` packages removes that dependency if needed.

## Defect found by testing

The WCAG test on tokens failed on the first run: `--border-strong` (`#5a4f94`) was 2.69:1 against `--bg`, below the 3:1 needed for control outlines (WCAG 1.4.11). It is now `#7b70b8`, and `Input` uses `--border-strong` for its border instead of the decorative `--border`.

## Dependency versions (resolved, from `pnpm -r ls`)

| Package | Version |
|---|---|
| next | 16.4.6 |
| react, react-dom | 19.3.1 |
| tailwindcss, @tailwindcss/postcss | 4.3.5 |
| typescript | 5.9.3 |
| eslint | 9.39.5 |
| eslint-config-next | 16.4.6 |
| typescript-eslint | 8.74.0 |
| eslint-plugin-jsx-a11y | 6.10.2 |
| eslint-plugin-react-hooks | 5.2.0 |
| vitest | 3.2.7 |
| @vitejs/plugin-react | 5.2.0 |
| @testing-library/react / jest-dom / user-event | 16.3.3 / 6.10.0 / 14.6.13 |
| jsdom | 26.1.0 |
| prettier | 3.10.1 |

Newer majors exist on npm (TypeScript 7.0.2, ESLint 10.16.0, Vitest 5.1.2). I deliberately stayed on TypeScript 5.9, ESLint 9 and Vitest 3, which the Next 16 ESLint config and the testing plugins are known to support. Only runtime dependencies are `next`, `react`, `react-dom` and the local `@untold/ui`; there is no animation, icon or class-name library.

## Commands and results (from the repo root)

| Command | Result |
|---|---|
| `pnpm install` | 464 packages added; lockfile written. pnpm reported `esbuild` build script as ignored (not needed: Vitest and Next use the prebuilt binary). |
| `pnpm typecheck` | `packages/ui` Done, `apps/web` Done (strict, `noUncheckedIndexedAccess`) |
| `pnpm lint` | `packages/ui` Done, `apps/web` Done; 0 errors, 0 warnings (one early warning for the anonymous default export in `postcss.config.mjs` was fixed) |
| `pnpm format:check` | `All matched files use Prettier code style!` |
| `pnpm test` | `packages/ui`: 2 files, **39 passed**. `apps/web`: 1 file, **6 passed**. Total 45. |
| `pnpm build` | Next.js 16.4.6 (Turbopack): compiled, TypeScript finished, 4 static pages generated. Routes: `/`, `/_not-found`, `/design`, all static. |
| `next start` smoke test | `/` 200 with one `<h1>`; `/design` 200 with one `<h1>`; `/nope` 404; `<html lang="en">`; no `X-Powered-By` header |
| Built CSS check | Contains `.bg-accent`, `.rounded-card`, `.untold-fog`, `--accent:#c9a45c`, `prefers-reduced-motion`, `.font-display`, `--font-display-face` (Tailwind scanned the shared package) |
| `uv run ruff check . ../../tests` (services/api) | `All checks passed!` |
| `uv run pytest -q -rs` (services/api) | **358 passed, 2 skipped** (the opt-in live Supabase tests); identical to the task 1.5 result |

## Test coverage

- Tokens (24): every text colour against all four backgrounds is at least 4.5:1; `--on-accent` on both gold values; `--border-strong` at least 3:1; no hard-coded colour (hex, `rgb()`, `hsl()`) in any component source.
- Components (15): button default type and disabled behaviour, link rendering, heading level independent of size, input label/hint/error association and `aria-invalid`, loading as `status`, error as `alert` with action, empty state, card frame accessible name and hidden artwork, nav current page, mobile menu `aria-expanded`, Escape closes and restores focus, link choice closes menu, shell landmarks and skip link.
- Web (6): landing has one `h1`, the journey lists every step, the only CTA is a working anchor and no link points to an unbuilt auth route, the card is an honest empty state, the shell nav marks the current page, `/design` renders the three states, and not-found links home.

## Accessibility and responsive notes

Skip link, `banner`/`main`/`contentinfo` landmarks, `aria-current`, visible focus outlines on every control, 44px minimum control height, `lang="en"`, and `colorScheme: dark`. Layouts use mobile-first Tailwind breakpoints (single column, `sm`/`lg` grids, inline nav from `md`). **These were checked by tests and markup review only, not in a browser.**

## Not done

- Visual review in a browser at mobile and desktop widths; Lighthouse or axe scan.
- Playwright E2E (task 1.7 and later).
- Reveal animation with a skip control (spec 12.7). The only motion present is decorative CSS.
- `card-renderer`, `identity-schema` packages (still empty directories).
