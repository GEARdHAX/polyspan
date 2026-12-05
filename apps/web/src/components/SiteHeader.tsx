import Image from 'next/image';
import Link from 'next/link';
import { site } from '@/lib/site';
import { NavLinks } from './NavLinks';
import { Container, ExternalMark } from './ui';

export function SiteHeader() {
  return (
    <header className="sticky top-0 z-40 border-b-2 border-ink bg-paper/95 backdrop-blur supports-[backdrop-filter]:bg-paper/85">
      <Container className="flex h-16 items-center justify-between gap-4">
        <Link href="/" className="-ml-2 shrink-0 rounded-md px-2 py-1" aria-label="Polyspan home">
          {/* The full logo with a transparent background. Its cat face is transparent too, so keep it on light surfaces. */}
          <Image
            src="/brand/polyspan-logo.webp"
            alt=""
            width={1200}
            height={400}
            priority
            className="h-11 w-auto"
          />
        </Link>
        <NavLinks repoUrl={site.repoUrl} externalMark={<ExternalMark />} />
      </Container>
    </header>
  );
}
