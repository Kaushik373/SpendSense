import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  /* config options here */
  cacheComponents: true,
  experimental: {
    // Statement uploads go through a Server Action; the default 1 MB limit is too small.
    // 11 MB = the backend's 10 MB file limit plus the other form fields.
    serverActions: { bodySizeLimit: "11mb" },
  },
  partialPrefetching: true,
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
