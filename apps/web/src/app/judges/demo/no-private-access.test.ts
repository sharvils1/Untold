import { readdirSync, readFileSync } from "node:fs";
import { join, resolve } from "node:path";
import { describe, expect, it } from "vitest";

const SRC = resolve(__dirname, "../../..");
const DIRS = ["app/judges/demo", "components/judge-demo", "lib/judge"].map((d) => join(SRC, d));

function files(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((e) =>
    e.isDirectory()
      ? files(join(dir, e.name))
      : /\.(ts|tsx)$/.test(e.name) && !/\.test\./.test(e.name)
        ? [join(dir, e.name)]
        : [],
  );
}

const sources = DIRS.flatMap(files).map((f) => ({
  f: f.slice(SRC.length),
  t: readFileSync(f, "utf8"),
}));

describe("the public judge demo can only read public data", () => {
  it("finds its own source files", () => {
    expect(sources.length).toBeGreaterThanOrEqual(8);
  });

  it("never uses the authenticated API client, server actions, cookies or session helpers", () => {
    const forbidden: [RegExp, string][] = [
      [/@\/lib\/api\/client/, "authenticated API client"],
      [/["']use server["']/, "server action"],
      [/\/actions["']/, "an actions module"],
      [/next\/headers/, "cookies or headers"],
      [/@\/lib\/supabase/, "Supabase session"],
      [/@\/lib\/auth/, "auth session"],
      [/@\/app\/app\//, "a signed-in route"],
    ];
    for (const { f, t } of sources)
      for (const [re, what] of forbidden) expect(re.test(t), `${f} uses ${what}`).toBe(false);
  });

  it("makes no request of its own and writes nothing", () => {
    for (const { f, t } of sources) {
      expect(/\bfetch\(/.test(t), `${f} calls fetch`).toBe(false);
      expect(/method:\s*["'](POST|PUT|PATCH|DELETE)["']/i.test(t), `${f} sends a write`).toBe(
        false,
      );
      expect(/<(form|button|input|select|textarea)\b/i.test(t), `${f} has a control`).toBe(false);
    }
  });

  it("reads profiles only through the public reader", () => {
    const readers = sources.filter(({ t }) => /@\/lib\/api\//.test(t));
    for (const { f, t } of readers) {
      const imports = [...t.matchAll(/from "(@\/lib\/api\/[^"]+)"/g)].map((m) => m[1]);
      for (const i of imports) expect(["@/lib/api/public", "@/lib/api/types"], f).toContain(i);
    }
  });

  it("never links into the signed-in product except the explicit entry link", () => {
    for (const { f, t } of sources) {
      expect(/["'`]\/app(\/|["'`])/.test(t), `${f} links to /app`).toBe(false);
      const signIns = t.match(/\/sign-(in|up)/g) ?? [];
      if (signIns.length > 0) expect(t, f).toContain("data-full-product");
    }
  });
});
