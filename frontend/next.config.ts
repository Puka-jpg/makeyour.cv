import type { NextConfig } from "next";

const apiUrl = process.env.API_URL ?? "http://127.0.0.1:8080";

const nextConfig: NextConfig = {
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  experimental: {
    // CV import can take ~40s with one AI retry; next's default 30s cut it off mid-save
    proxyTimeout: 90_000,
  },
  // FastAPI routes end in "/"; Next's slash redirect would bounce the browser to the backend origin
  skipTrailingSlashRedirect: true,
  // same-origin API so the refresh cookie works without CORS
  async rewrites() {
    return [
      { source: "/api/:path*/", destination: `${apiUrl}/api/:path*/` },
      { source: "/api/:path*", destination: `${apiUrl}/api/:path*` },
    ];
  },
};

export default nextConfig;
