import localFont from 'next/font/local';

// All fonts are self-hosted from npm packages under the SIL Open Font License 1.1 (see THIRD_PARTY_NOTICES.md).
// next/font copies them into the build output; no font is loaded from a third-party server.
export { GeistSans } from 'geist/font/sans';
export { GeistMono } from 'geist/font/mono';

export const spaceGrotesk = localFont({
  src: '../../node_modules/@fontsource-variable/space-grotesk/files/space-grotesk-latin-wght-normal.woff2',
  variable: '--font-space-grotesk',
  weight: '300 700',
  display: 'swap',
  fallback: ['ui-sans-serif', 'system-ui', 'sans-serif'],
});
