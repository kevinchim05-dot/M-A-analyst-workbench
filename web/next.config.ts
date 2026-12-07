import type { NextConfig } from "next";

// Built as a fully static site (`out/`) and served from Cloudflare Pages.
// Cache Components and Partial Prefetching need a Next.js server, so they stay
// off: the bundled static-exports guide says to disable them with `output: "export"`.
const nextConfig: NextConfig = {
  output: "export",
  images: { unoptimized: true },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
