import type { NextConfig } from "next";

const config: NextConfig = {
  reactStrictMode: true,
  // @untold/ui and @untold/card-renderer are consumed as TypeScript source.
  transpilePackages: ["@untold/ui", "@untold/card-renderer"],
  poweredByHeader: false,
};

export default config;
