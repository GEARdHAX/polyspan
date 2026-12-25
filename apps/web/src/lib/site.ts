/**
 * Site-wide settings.
 *
 * NEXT_PUBLIC_SITE_URL: the public address of the website, for example https://example.org (no domain is decided
 * yet). It is read at build time. When it is not set, the build emits no canonical URLs, no absolute Open Graph URLs
 * and an empty sitemap, rather than guessing a domain.
 */
function readSiteUrl(): URL | undefined {
  const raw = process.env.NEXT_PUBLIC_SITE_URL?.trim();
  if (!raw) return undefined;
  let url: URL;
  try {
    url = new URL(raw);
  } catch {
    throw new Error(`NEXT_PUBLIC_SITE_URL is not a valid URL: "${raw}"`);
  }
  if (url.protocol !== 'https:' && url.protocol !== 'http:') {
    throw new Error('NEXT_PUBLIC_SITE_URL must start with https:// or http://');
  }
  // Normalise to the origin plus path, always ending in "/".
  url.search = '';
  url.hash = '';
  if (!url.pathname.endsWith('/')) url.pathname += '/';
  return url;
}

export const siteUrl = readSiteUrl();

/** An absolute URL for a site path, or undefined when no site URL is configured. */
export function absoluteUrl(path: string): string | undefined {
  if (!siteUrl) return undefined;
  return new URL(path.replace(/^\//, ''), siteUrl).toString();
}

export const site = {
  name: 'Polyspan',
  agent: 'Pounce',
  headline: 'Too lazy to handle cold outreach? Good. Pounce isn’t.',
  description:
    'Polyspan is a free, open-source command-line tool for personalised email outreach. Bring your contacts in a ' +
    'Google Sheet; it sends from your own Gmail account, refuses to email the same person twice, and tracks ' +
    'replies and bounces. Nothing is sent until you turn sending on.',
  repoUrl: 'https://github.com/GEARdHAX/polyspan',
  discordUrl: 'https://discord.gg/PrrUQPJTjy',
  licence: 'MIT',
} as const;

/** A link to a file in the repository on GitHub (the authoritative documentation). */
export function repoFile(path: string): string {
  return `${site.repoUrl}/blob/main/${path}`;
}

export const nav = [
  { href: '/docs/getting-started/', label: 'Get started' },
  { href: '/docs/', label: 'Docs' },
  { href: '/contributing/', label: 'Contribute' },
  { href: '/roadmap/', label: 'Roadmap' },
  { href: '/security/', label: 'Security' },
] as const;
