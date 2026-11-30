import type { NextConfig } from "next";

const config: NextConfig = {
  reactStrictMode: true,
  // @untold/ui is consumed as TypeScript source.
  transpilePackages: ["@untold/ui"],
  poweredByHeader: false,
};

export default config;
