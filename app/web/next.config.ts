import type { NextConfig } from "next";

const isDev = process.env.NODE_ENV !== "production";

// The browser talks to one API origin: the deployed backend, or whatever NEXT_PUBLIC_API_URL points at.
const apiOrigin = (() => {
  const raw = process.env.NEXT_PUBLIC_API_URL ?? "https://corroborate-backend.vercel.app";
  try {
    return new URL(raw).origin;
  } catch {
    throw new Error(`NEXT_PUBLIC_API_URL is not a valid URL: ${raw}`);
  }
})();

const connectSources = ["'self'", "https://corroborate-backend.vercel.app", apiOrigin, ...(isDev ? ["ws:"] : [])];

const contentSecurityPolicy = [
  "default-src 'self'",
  `connect-src ${[...new Set(connectSources)].join(" ")}`,
  "img-src 'self' data: blob:",
  "style-src 'self' 'unsafe-inline'",
  // Next's dev server evaluates modules at runtime; production does not.
  `script-src 'self' 'unsafe-inline'${isDev ? " 'unsafe-eval'" : ""}`,
  "font-src 'self'",
  "frame-ancestors 'none'",
].join("; ");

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
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "Content-Security-Policy", value: contentSecurityPolicy },
          { key: "X-Content-Type-Options", value: "nosniff" },
          { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
        ],
      },
    ];
  },
};

export default nextConfig;
