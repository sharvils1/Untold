import { defineConfig } from "@playwright/test";

/**
 * End-to-end tests for the PUBLIC judge demo (/judges/demo/*), run against a SEEDED local stack.
 *
 * Same local stack as playwright.config.ts (throwaway PostgreSQL, the real API, the real Next.js
 * build, a Supabase Auth test double, a FAKE image provider), but the demo seed runs first, so the
 * fictional community, the judge account, Circles and the fake-provider portraits exist. The main
 * suite runs unseeded because its social test expects an empty Discover page, so these tests live
 * apart:  pnpm e2e:judges
 *
 * Nothing here calls OpenAI, Supabase or any production service. The portraits are drawn by the
 * fake provider and are labelled as placeholders.
 */
const WEB = "http://127.0.0.1:3010";
const AUTH = "http://127.0.0.1:54421";
const API = "http://127.0.0.1:8010";

export default defineConfig({
  testDir: "./tests/e2e-judges",
  testMatch: "*.spec.ts",
  fullyParallel: false,
  workers: 1,
  timeout: 120_000,
  reporter: [["list"]],
  use: { baseURL: WEB, channel: "msedge", trace: "retain-on-failure" },
  webServer: [
    {
      command: "uv run python ../../tests/e2e/stack.py",
      cwd: "services/api",
      // "DEMO READY" is printed after the seed finishes. "READY" alone is printed before it.
      wait: { stdout: /DEMO READY/ },
      timeout: 600_000,
      reuseExistingServer: false,
      env: { UNTOLD_DEMO_SEED: "1" },
    },
    {
      command: "pnpm --filter web build && pnpm --filter web exec next start -p 3010 -H 127.0.0.1",
      url: WEB,
      timeout: 300_000,
      reuseExistingServer: false,
      env: {
        NEXT_PUBLIC_SUPABASE_URL: AUTH,
        NEXT_PUBLIC_SUPABASE_ANON_KEY: "local-test-anon-key",
        NEXT_PUBLIC_API_BASE_URL: API,
        NEXT_PUBLIC_DEMO_SEEDED: "1",
        NEXT_PUBLIC_PLACEHOLDER_AVATARS: "1",
      },
    },
  ],
});
