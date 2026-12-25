import { repoFile, site } from '@/lib/site';
import { Container, DiscordIcon, SmartLink } from './ui';

const columns = [
  {
    title: 'Use it',
    links: [
      { href: '/docs/getting-started/', label: 'Get started' },
      { href: '/docs/', label: 'Documentation' },
      { href: repoFile('docs/daily-routine.md'), label: 'Command reference' },
    ],
  },
  {
    title: 'Build it',
    links: [
      { href: '/contributing/', label: 'Contribute' },
      { href: '/roadmap/', label: 'Roadmap' },
      { href: repoFile('CODE_OF_CONDUCT.md'), label: 'Code of Conduct' },
    ],
  },
  {
    title: 'Trust',
    links: [
      { href: '/security/', label: 'Security' },
      { href: repoFile('PRIVACY.md'), label: 'Privacy' },
      { href: repoFile('TERMS.md'), label: 'Terms' },
      { href: repoFile('LICENSE'), label: 'MIT licence' },
    ],
  },
];

export function SiteFooter() {
  return (
    <footer className="border-t-2 border-ink bg-paper-deep">
      <Container className="grid gap-10 py-14 md:grid-cols-[1.4fr_repeat(3,1fr)]">
        <div>
          <p className="font-display text-2xl font-bold">Polyspan</p>
          <p className="mt-2 max-w-xs text-muted">
            You handle the conversations. {site.agent} handles the busywork.
          </p>
          <p className="mt-4 text-sm text-muted">
            Free and open source under the {site.licence} licence. Built by volunteers.
          </p>
          <a
            href={site.discordUrl}
            className={[
              'mt-5 inline-flex min-h-11 items-center gap-2 rounded-lg border-2 border-ink bg-lavender px-4 py-2',
              'font-display font-bold text-ink shadow-hard transition-[transform,box-shadow] duration-100',
              'motion-safe:hover:-translate-x-px motion-safe:hover:-translate-y-px motion-safe:hover:shadow-hard-lg',
              'motion-safe:active:translate-x-[3px] motion-safe:active:translate-y-[3px] active:shadow-none',
            ].join(' ')}
          >
            <DiscordIcon />
            Join the Discord
          </a>
        </div>
        {columns.map((column) => (
          <nav key={column.title} aria-label={column.title}>
            <p className="font-display font-bold">{column.title}</p>
            <ul className="mt-3 space-y-2">
              {column.links.map((link) => (
                <li key={link.href}>
                  <SmartLink href={link.href} className="link">
                    {link.label}
                  </SmartLink>
                </li>
              ))}
            </ul>
          </nav>
        ))}
      </Container>
      <Container className="border-t-2 border-ink/15 py-6 text-sm text-muted">
        <p>
          This website is static: no accounts, no cookies, no analytics, and it cannot send email. Polyspan itself runs
          on your own computer.
        </p>
        <p className="mt-2">
          Fonts: Geist and Geist Mono (
          <a href="/licenses/geist-OFL.txt" className="link">
            licence
          </a>
          ) and Space Grotesk (
          <a href="/licenses/space-grotesk-OFL.txt" className="link">
            licence
          </a>
          ), under the SIL Open Font License 1.1.
        </p>
      </Container>
    </footer>
  );
}
