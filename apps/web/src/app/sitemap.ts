import type { MetadataRoute } from 'next';
import { routes } from '@/lib/routes';
import { absoluteUrl, siteUrl } from '@/lib/site';

export const dynamic = 'force-static';

// A sitemap needs absolute URLs. Without NEXT_PUBLIC_SITE_URL the sitemap is valid but empty, instead of guessing a
// domain. Set the variable at build time to list every page.
export default function sitemap(): MetadataRoute.Sitemap {
  if (!siteUrl) return [];
  return routes.map((path) => ({
    url: absoluteUrl(path)!,
    changeFrequency: 'monthly',
    priority: path === '/' ? 1 : 0.7,
  }));
}
