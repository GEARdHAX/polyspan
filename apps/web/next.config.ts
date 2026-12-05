import type { NextConfig } from 'next';

/**
 * The website is a fully static export: `npm run build` writes plain HTML, CSS and JS to `out/`.
 * There is no server, API route, database, cookie or analytics script.
 */
const nextConfig: NextConfig = {
  output: 'export',
  // Every route is written as `<route>/index.html`, which works on any static host.
  trailingSlash: true,
  // Static export cannot optimise images at request time; the images in `public/` are pre-optimised.
  images: { unoptimized: true },
  reactStrictMode: true,
  poweredByHeader: false,
  // Stop `next dev` and `next build` from writing their generated instruction files into this folder.
  agentRules: false,
  experimental: {
    agentUpgrade: false,
  },
  turbopack: {
    // This app is self-contained; do not look for a workspace above `apps/web`.
    root: import.meta.dirname,
  },
};

export default nextConfig;
