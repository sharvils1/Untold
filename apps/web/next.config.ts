import type { NextConfig } from "next";

const config: NextConfig = {
  reactStrictMode: true,
  // @untold/ui and @untold/card-renderer are consumed as TypeScript source.
  transpilePackages: ["@untold/ui", "@untold/card-renderer"],
  poweredByHeader: false,
  // The avatar form sends an optional photo (the API accepts up to 4 MB) through a server action.
  experimental: { serverActions: { bodySizeLimit: "5mb" } },
};

export default config;
