# Task 1.6 evidence: frontend foundation

Environment: Windows, PowerShell, Node 22.18.0, pnpm 10.15.0.

## Verification level

Typecheck, lint, format, unit/component tests and the production build all ran and passed. The production server was also started and four routes were requested over HTTP. The first pass used no browser. A follow-up visual QA pass in Microsoft Edge (see [Visual QA pass](#visual-qa-pass)) covered five viewport widths, keyboard use, reduced motion and fonts. There is no Playwright E2E suite yet (it starts at task 1.7). Real Supabase integration is still outstanding (tasks 1.4 and 1.5), and no part of this task touches it.

Note: the font, navigation and accessibility details below were superseded by the QA pass. Fonts are now bundled locally, `/design` is no longer in the navigation, and the test count is 50.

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

## Visual QA pass

Browser: Microsoft Edge 158.0.4370.45 (installed copy), driven by `playwright-core` 1.65.1 against `next start` on the production build. Script: `apps/web/qa/visual-qa.mjs` (`pnpm --filter web qa:visual [baseUrl] [outDir]`). It writes screenshots and `qa-report.json`, and exits non-zero on any hard check failure. This is a QA tool, not the E2E suite.

Viewports: 1440x900, 1280x800, 768x1024, 390x844, 360x740.

### What the script checks at every width

Horizontal overflow; web fonts reaching the `loaded` state; mirror-frame and card dimensions; heading outline (exactly one `h1`, no skipped levels); visible link and button height at least 40px; rendered text contrast (nearest opaque background, 4.5:1 or 3:1 for 24px and up); nav mode (menu button below 768px, inline links from 768px); mobile menu `aria-expanded`, Escape closes it and focus returns to the toggle; every Tab stop shows an outline and the skip link comes first; skip link moves to `#main`; CTA hover changes the background; `/design` renders with `noindex` and no overflow; with `reducedMotion: "reduce"` the fog, glint and rise animations compute to `none` (and without it the fog animates); no console errors, failed requests or requests to any other host.

### Findings and fixes

| # | Finding (how it was found) | Fix |
|---|---|---|
| 1 | Hard vertical seam inside the mirror glass near its right edge, at 1440, 1280 and 768 (screenshots). Cause: the fog layer is exactly the frame size and its drift animation translates it by 4%, exposing its edge. | Fog layer overscans the frame (`-inset-[10%]`) in `MirrorFrame`. |
| 2 | "No card yet" was an `h2` inside the "Built from what you keep." `h2` section; the same in `/design`, where state examples were `h2` under `h2` section titles (heading outline in the report). | `LoadingState`, `ErrorState`, `EmptyState` take `headingLevel` (default `h2`); the landing card and `/design` examples use `h3`. A new web test that walks the outline failed before the fix and passes after. |
| 3 | Nav links were 33px tall and the brand link 28px (target-size check). They passed WCAG 2.2 AA (24px) but were below the 44px used by every other control. | Nav links and the brand link get `min-h-11`; mobile menu links fill the row. |
| 4 | Console error on load: `/favicon.ico` 404 (console listener; confirmed with a direct request). | `src/app/icon.svg` (gold arch on navy). The page now declares `/icon.svg`, so the browser no longer requests `/favicon.ico`. The icon's two colours are literal hex values because CSS variables do not apply in a favicon. |
| 5 | Journey grid at 1280 and 1440 showed 3 + 3 + 1, leaving "Share" alone (screenshot). | `lg:grid-cols-4` gives 4 + 3. |
| 6 | Skip link on focus had only the browser's default 1px outline (Tab-stop check). | Explicit 2px `outline-text` with offset. |

Not a defect: the first run reported a Tab stop with no outline after the CTA. That was `<body>`. Past the last focusable element focus leaves the page. The script now stops there.

### Final run (after fixes)

`qa exit=0`, `failures: []` at all five widths.

| Width | Nav | Mirror (px) | Card (px) | Tab order |
|---|---|---|---|---|
| 1440 | inline links | 448x516 | 384x538 | Skip to content, UNTOLD, The mirror, The journey, See how the mirror works |
| 1280 | inline links | 448x516 | 384x538 | same |
| 768 | inline links | 448x516 | 384x538 | same |
| 390 | menu button | 350x420 | 350x490 | Skip to content, UNTOLD, Menu, See how the mirror works |
| 360 | menu button | 320x420 | 320x448 | same |

At every width: no overflow, no text below the contrast threshold, no target under 40px, fonts `display` and `body` loaded, no external requests, and reduced motion leaves all three animations `none`. Heading outline on `/`: h1, then h2 journey with seven h3 steps, h2 promises with three h3, h2 card section with h3 "No card yet".

### Design reference route

`/design` is removed from the navigation (`src/copy/haunted.ts`). It is still built and served, and still has `robots: { index: false }`; the browser check confirmed `<meta name="robots" content="noindex">`. Tests assert no rendered link points to it and that its metadata keeps `index: false`. Anyone with the URL can still open it. It contains no user data.

### Fonts

`next/font/google` is replaced by `next/font/local` with bundled Fraunces and Inter variable WOFF2 files (Latin subset, SIL OFL 1.1, licences committed; see `apps/web/src/fonts/README.md`). Evidence that the build does not download fonts:

- Source has 0 references to `next/font/google`, `fonts.googleapis` or `fonts.gstatic`; the build output in `.next` has 0 as well.
- `next build` succeeded after deleting `.next`, with `HTTP_PROXY` and `HTTPS_PROXY` set to a closed port (`127.0.0.1:9`). This supports the result but is not proof on its own, since Next may not route every request through the proxy. The source and output checks above are the main evidence.
- The build emits `fraunces_latin_wght_normal-*.woff2` and `inter_latin_wght_normal-*.woff2` under `.next/static/media`, and the browser loaded both from the local server with no requests to any other host.

Trade-off: only the Latin subset ships, so other scripts fall back to system fonts.

### Screenshots (committed)

`docs/kiro-usage/screenshots/task-1.6-qa/`: `desktop-1440-home-fold.png`, `desktop-1440-home-full.png`, `desktop-1440-skip-link-focus.png`, `desktop-1440-cta-focus-hover.png`, `mobile-390-home-fold.png`, `mobile-390-menu-open.png`, `mobile-360-home-full.png`, `qa-report.json`. The script also produces laptop, tablet and `/design` captures; they were reviewed but not committed, to keep the repository small.

### Regression after the QA pass

| Command | Result |
|---|---|
| `pnpm typecheck` | `packages/ui` Done, `apps/web` Done |
| `pnpm lint` | Done for both, 0 problems |
| `pnpm format:check` | `All matched files use Prettier code style!` |
| `pnpm test` | `packages/ui` **40 passed**, `apps/web` **10 passed** (50 total) |
| `pnpm build` (no `.next`, proxy blocked) | compiled; routes `/`, `/_not-found`, `/design`, `/icon.svg` |
| Browser QA | exit 0, no failures |
| Backend | not re-run: this pass changed no shared or backend configuration (only `apps/web`, `packages/ui`, `.gitignore`, the lockfile and docs). The last run was 358 passed, 2 skipped. |

### Still not checked

Real devices and touch input; Safari and Firefox; Windows High Contrast / forced colours; screen readers (NVDA, VoiceOver); 200% zoom and text spacing. The contrast check is a heuristic over solid backgrounds. Text over the mirror's gradient was checked by eye only.
