import { Card, Container, PageHeader, SmartLink } from '@/components/ui';
import { pageMetadata } from '@/lib/metadata';
import { repoFile } from '@/lib/site';

export const metadata = pageMetadata({
  title: 'Documentation',
  description:
    'A guide to the Polyspan documentation: setting up the command-line tool, the daily routine, tracking, architecture and contributing.',
  path: '/docs/',
});

type Doc = { href: string; title: string; text: string };

const groups: Array<{ id: string; title: string; intro: string; docs: Doc[] }> = [
  {
    id: 'use',
    title: 'Use Polyspan',
    intro: 'Install the command-line tool, connect your own sheet and Gmail, and work safely every day.',
    docs: [
      {
        href: '/docs/getting-started/',
        title: 'Getting started',
        text: 'Install, configure, connect Google and run your first preview. Start here.',
      },
      {
        href: repoFile('docs/daily-routine.md'),
        title: 'Daily routine and command reference',
        text: 'Every command and option, and a safe everyday workflow.',
      },
      {
        href: repoFile('docs/tracking-setup.md'),
        title: 'Open and click tracking (optional)',
        text: 'Off by default. What it needs, and why open counts are approximate.',
      },
      {
        href: repoFile('docs/refresh-task.md'),
        title: 'Scheduled refresh on Windows',
        text: 'Refresh replies and bounces automatically with a scheduled task.',
      },
    ],
  },
  {
    id: 'understand',
    title: 'Understand the code',
    intro: 'How the pieces fit together, and what is finished, drafted or only planned.',
    docs: [
      {
        href: repoFile('docs/ARCHITECTURE.md'),
        title: 'Architecture',
        text: 'Commands, configuration, Gmail sign-in, the sending workflow, the database and tracking.',
      },
      {
        href: repoFile('docs/IMPLEMENTATION_STATUS.md'),
        title: 'Implementation status',
        text: 'What is done and tested, what is an untested draft, and what is planned.',
      },
      {
        href: repoFile('backend/README.md'),
        title: 'Backend package',
        text: 'Database migrations and the template engine, plus the untested application draft.',
      },
      {
        href: repoFile('docs/design/desktop-architecture.md'),
        title: 'Desktop architecture (proposal)',
        text: 'A design for a future desktop app. No desktop code exists yet.',
      },
      {
        href: repoFile('docs/design/campaign-engine.md'),
        title: 'Campaign engine design',
        text: 'The design behind the migrations and the template engine.',
      },
    ],
  },
  {
    id: 'contribute',
    title: 'Contribute',
    intro: 'Everything you need to make your first pull request.',
    docs: [
      { href: '/contributing/', title: 'How to contribute', text: 'Set-up, tests, picking a task and opening a pull request.' },
      {
        href: repoFile('CONTRIBUTING.md'),
        title: 'Contributing guide',
        text: 'The full rules: AI-assisted contributions, branch names, commit messages and reviews.',
      },
      {
        href: repoFile('docs/contributors/GOOD_FIRST_ISSUES.md'),
        title: 'Good first issues',
        text: 'Small, well-defined tasks for your first contribution.',
      },
      {
        href: repoFile('docs/contributors/README.md'),
        title: 'Contributor task directory',
        text: 'Every task by level, with acceptance criteria and testing notes.',
      },
      { href: '/roadmap/', title: 'Roadmap', text: 'Community priorities, in order, without dates.' },
    ],
  },
  {
    id: 'policies',
    title: 'Policies',
    intro: 'How the project handles security, privacy and conduct.',
    docs: [
      { href: '/security/', title: 'Security', text: 'How to report a vulnerability responsibly.' },
      { href: repoFile('PRIVACY.md'), title: 'Privacy', text: 'What Polyspan stores, where, and what it never collects.' },
      { href: repoFile('TERMS.md'), title: 'Terms of use', text: 'Your responsibilities when you send email with Polyspan.' },
      { href: repoFile('CODE_OF_CONDUCT.md'), title: 'Code of Conduct', text: 'How we treat each other in this project.' },
      { href: repoFile('LICENSE'), title: 'MIT licence', text: 'The licence for the code and for contributions.' },
    ],
  },
];

export default function DocsIndex() {
  return (
    <>
      <PageHeader
        eyebrow="Documentation"
        title="Find the right guide"
        intro={
          <p>
            The Markdown files in the repository are the authoritative documentation. This page points you to the right
            one; links marked with an arrow open the file on GitHub.
          </p>
        }
      />
      <Container className="py-16">
        <nav aria-label="Documentation sections" className="mb-12 flex flex-wrap gap-3">
          {groups.map((group) => (
            <a
              key={group.id}
              href={`#${group.id}`}
              className="rounded-lg border-2 border-ink bg-paper px-3 py-1.5 font-medium shadow-hard-sm hover:bg-lime"
            >
              {group.title}
            </a>
          ))}
        </nav>
        <div className="space-y-16">
          {groups.map((group) => (
            <section key={group.id} aria-labelledby={group.id}>
              <h2 id={group.id} className="text-3xl">
                {group.title}
              </h2>
              <p className="mt-2 text-lg text-muted">{group.intro}</p>
              <ul className="mt-6 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
                {group.docs.map((doc) => (
                  <Card as="li" key={doc.href} className="relative p-5 focus-within:bg-lime hover:bg-lime">
                    <h3 className="text-lg">
                      <SmartLink href={doc.href} className="after:absolute after:inset-0 after:content-['']">
                        {doc.title}
                      </SmartLink>
                    </h3>
                    <p className="mt-1.5">{doc.text}</p>
                  </Card>
                ))}
              </ul>
            </section>
          ))}
        </div>
      </Container>
    </>
  );
}
