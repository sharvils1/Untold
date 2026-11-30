import { defineConfig } from "@playwright/test";

/**
 * End-to-end tests for the identity journey (tests/e2e).
 *
 * The stack is LOCAL: throwaway PostgreSQL + the real UNTOLD API + the real Next.js production
 * build + a Supabase Auth-compatible test double (tests/e2e/fake_supabase_auth.py). It is not
 * Supabase. Uses the installed Microsoft Edge (no browser download).
 */
const WEB = "http://127.0.0.1:3010";
const AUTH = "http://127.0.0.1:54421";
const API = "http://127.0.0.1:8010";

export default defineConfig({
  testDir: "./tests/e2e",
  testMatch: "*.spec.ts",
  fullyParallel: false,
  workers: 1,
  timeout: 60_000,
  reporter: [["list"]],
  use: { baseURL: WEB, channel: "msedge", trace: "retain-on-failure" },
  webServer: [
    {
      command: "uv run python ../../tests/e2e/stack.py",
      cwd: "services/api",
      wait: { stdout: /READY/ },
      timeout: 120_000,
      reuseExistingServer: false,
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
      },
    },
  ],
});
