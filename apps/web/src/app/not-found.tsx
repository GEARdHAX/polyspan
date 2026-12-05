import type { Metadata } from 'next';
import { ButtonLink, Container } from '@/components/ui';

export const metadata: Metadata = {
  title: 'Page not found',
  robots: { index: false },
};

export default function NotFound() {
  return (
    <Container className="py-24">
      <p className="font-mono text-sm font-semibold">404</p>
      <h1 className="mt-2 text-4xl sm:text-5xl">Pounce looked everywhere. Nothing here.</h1>
      <p className="mt-4 max-w-xl text-lg text-muted">The page you asked for does not exist or has moved.</p>
      <div className="mt-8 flex flex-wrap gap-4">
        <ButtonLink href="/">Back to the home page</ButtonLink>
        <ButtonLink href="/docs/" variant="secondary">
          Documentation
        </ButtonLink>
      </div>
    </Container>
  );
}
