import Image from 'next/image';
import { ButtonLink, CodeBlock, Container, StatusPill } from '@/components/ui';
import { site } from '@/lib/site';

const firstCommands = `# Safe to run on a fresh clone: no Google sign-in, nothing sent
python -m pytest            # the test suite, with fake Gmail and Sheets
python run.py --help        # every command
python run.py validate      # your settings and the two safety locks
python run.py db status     # the local database version`;

export function Hero() {
  return (
    <section aria-labelledby="hero-title" className="relative overflow-hidden border-b-2 border-ink">
      <Container className="grid grid-cols-1 items-center gap-12 py-14 sm:py-20 lg:grid-cols-[1.15fr_1fr] [&>*]:min-w-0">
        <div>
          <Image
            src="/brand/polyspan-logo.webp"
            alt="Polyspan"
            width={1200}
            height={400}
            priority
            sizes="(min-width: 640px) 420px, 80vw"
            className="-ml-[4%] h-auto w-[80vw] max-w-[420px]"
          />
          <h1 id="hero-title" className="mt-4 text-4xl sm:text-5xl lg:text-6xl">
            Too lazy to handle cold outreach? <span className="bg-lime px-1 box-decoration-clone">Good.</span>{' '}
            Pounce isn&rsquo;t.
          </h1>
          <p className="mt-6 max-w-xl text-lg sm:text-xl">
            Bring your contacts in a Google Sheet. Polyspan prepares personalised emails, sends them from your own
            Gmail account, refuses to email the same person twice and keeps track of replies and bounces.{' '}
            <strong>Nothing is sent until you turn sending on.</strong>
          </p>
          <div className="mt-8 flex flex-wrap gap-4">
            <ButtonLink href="/docs/getting-started/">Get started</ButtonLink>
            <ButtonLink href={site.repoUrl} variant="secondary">
              View the code
            </ButtonLink>
          </div>
          <ul className="mt-8 flex flex-wrap gap-2" aria-label="At a glance">
            <li>
              <StatusPill status="working" label="Command-line tool" />
            </li>
            <li>
              <StatusPill status="working" label="Free and open source (MIT)" />
            </li>
            <li>
              <StatusPill status="planned" label="Desktop app: planned" />
            </li>
          </ul>
        </div>
        <div className="lg:pl-4">
          <CodeBlock label="Your first five minutes" code={firstCommands} />
          <p className="mt-4 text-sm text-muted">
            Real commands from the repository. You need Python 3.13 and Git; no Google account is needed to try these.
          </p>
        </div>
      </Container>
    </section>
  );
}
