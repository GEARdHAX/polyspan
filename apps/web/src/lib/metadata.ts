import type { Metadata } from 'next';
import { absoluteUrl, site, siteUrl } from './site';

// Social previews may appear on dark backgrounds, so this copy of the logo sits on the paper colour.
const ogImage = {
  url: '/brand/polyspan-logo.png',
  width: 1200,
  height: 400,
  alt: 'Polyspan logo: the word Polyspan with a sleeping cat',
};

/**
 * Metadata for one page. Canonical and Open Graph URLs are only emitted when NEXT_PUBLIC_SITE_URL is set: social
 * networks need absolute URLs, and the site must not assume a domain.
 */
export function pageMetadata({
  title,
  description,
  path,
}: {
  title?: string;
  description: string;
  path: string;
}): Metadata {
  const fullTitle = title ? `${title} | ${site.name}` : `${site.name}: personalised outreach from your own Gmail`;
  const url = absoluteUrl(path);
  return {
    title: title ?? { absolute: fullTitle },
    description,
    alternates: url ? { canonical: url } : undefined,
    openGraph: {
      type: 'website',
      siteName: site.name,
      title: fullTitle,
      description,
      ...(url ? { url, images: [ogImage] } : {}),
    },
    twitter: {
      card: url ? 'summary_large_image' : 'summary',
      title: fullTitle,
      description,
      ...(url ? { images: [ogImage.url] } : {}),
    },
  };
}

export const rootMetadata: Metadata = {
  ...(siteUrl ? { metadataBase: siteUrl } : {}),
  title: { default: site.name, template: `%s | ${site.name}` },
  description: site.description,
  applicationName: site.name,
  icons: { icon: [{ url: '/brand/polyspan-logo.png', type: 'image/png' }] },
  formatDetection: { email: false, address: false, telephone: false },
};
