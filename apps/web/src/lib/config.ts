/**
 * Public runtime configuration. Only NEXT_PUBLIC_* values are read here, so nothing secret can
 * reach the browser from this module. `process.env.NEXT_PUBLIC_*` must be referenced literally
 * for Next.js to inline it into client bundles.
 */
export class ConfigurationError extends Error {
  constructor(readonly missing: string[]) {
    super(`Missing or invalid configuration: ${missing.join(", ")}`);
    this.name = "ConfigurationError";
  }
}

export interface PublicConfig {
  supabaseUrl: string;
  supabaseAnonKey: string;
  apiBaseUrl: string;
}

function isHttpUrl(value: string | undefined): value is string {
  if (!value) return false;
  try {
    const u = new URL(value);
    return u.protocol === "http:" || u.protocol === "https:";
  } catch {
    return false;
  }
}

export function readPublicConfig(
  source: Record<string, string | undefined> = {
    NEXT_PUBLIC_SUPABASE_URL: process.env.NEXT_PUBLIC_SUPABASE_URL,
    NEXT_PUBLIC_SUPABASE_ANON_KEY: process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY,
    NEXT_PUBLIC_API_BASE_URL: process.env.NEXT_PUBLIC_API_BASE_URL,
  },
): PublicConfig {
  const missing: string[] = [];
  if (!isHttpUrl(source.NEXT_PUBLIC_SUPABASE_URL)) missing.push("NEXT_PUBLIC_SUPABASE_URL");
  if (!source.NEXT_PUBLIC_SUPABASE_ANON_KEY) missing.push("NEXT_PUBLIC_SUPABASE_ANON_KEY");
  if (!isHttpUrl(source.NEXT_PUBLIC_API_BASE_URL)) missing.push("NEXT_PUBLIC_API_BASE_URL");
  if (missing.length > 0) throw new ConfigurationError(missing);
  return {
    supabaseUrl: source.NEXT_PUBLIC_SUPABASE_URL!,
    supabaseAnonKey: source.NEXT_PUBLIC_SUPABASE_ANON_KEY!,
    apiBaseUrl: source.NEXT_PUBLIC_API_BASE_URL!.replace(/\/+$/, ""),
  };
}
