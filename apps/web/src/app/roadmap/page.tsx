import { Container, PageHeader, SmartLink, StatusPill } from '@/components/ui';
import { pageMetadata } from '@/lib/metadata';
import { repoFile } from '@/lib/site';

export const metadata = pageMetadata({
  title: 'Roadmap',
  description:
    'Community priorities for Polyspan, in order and without dates: foundation, an easier start, then a desktop app.',
  path: '/roadmap/',
});

const stages = [
  {
    id: 'foundation',
    title: 'Foundation',
    text: 'Make every contribution safe to accept.',
    items: [
      'Automatic tests on Linux and Windows for every pull request',
      'Tests for the drafted application code, so it can be trusted or fixed',
      'A reproducible installation that works first time on a fresh clone',
      'Security and privacy follow-ups: less personal data in logs, safer token storage',
      'Published contacts and a public community channel',
    ],
  },
  {
    id: 'easier-start',
    title: 'Easier start',
    text: 'Help new users succeed with the command-line tool.',
    items: [
      'A troubleshooting guide and a more helpful validate command',
      'A demo mode with simulated Google services, to try Polyspan without a Google account',
      'Simpler guidance for creating your own Google OAuth client',
      'Clearer reports',
    ],
  },
  {
    id: 'desktop',
    title: 'Desktop app',
    text: 'Usable without a terminal, once the foundation is in place.',
    items: [
      'Finish and test the backend application layer',
      'A local communication layer between the app and the Python code',
      'A basic desktop application; all rules, including the safety locks, stay in Python',
    ],
  },
];

const ideas = [
  'More contact sources (CSV import is already a contributor task)',
  'Other email providers besides Gmail',
  'Better follow-up reporting (a read-only report first)',
];

export default function Roadmap() {
  return (
    <>
      <PageHeader
        eyebrow="Roadmap"
        title="Where Polyspan is heading"
        intro={
          <p>
            Community priorities, in order. There are no dates: Polyspan is built by volunteers, and a stage is finished
            when its acceptance criteria are met, not on a schedule.
          </p>
        }
      />
      <Container className="py-16">
        <section aria-labelledby="today" className="mb-14 rounded-xl border-2 border-ink bg-lime p-6 shadow-hard">
          <h2 id="today" className="text-2xl">
            Today
          </h2>
          <p className="mt-2 max-w-3xl">
            The command-line tool works and is tested: preview, sending with safeguards, reply and bounce detection, the
            daily routine and the local database. The desktop app is a design only, and the campaign manager code is an
            untested draft.
          </p>
        </section>

        <ol className="space-y-10">
          {stages.map((stage, index) => (
            <li key={stage.id}>
              <section
                aria-labelledby={stage.id}
                className="grid gap-6 rounded-xl border-2 border-ink bg-paper p-6 shadow-hard md:grid-cols-[220px_1fr]"
              >
                <div>
                  <p className="font-mono text-sm font-semibold">Stage {index + 1}</p>
                  <h2 id={stage.id} className="mt-1 text-2xl">
                    {stage.title}
                  </h2>
                  <p className="mt-2 text-muted">{stage.text}</p>
                  <div className="mt-3">
                    <StatusPill status="planned" label="Open" />
                  </div>
                </div>
                <ul className="space-y-3">
                  {stage.items.map((item) => (
                    <li key={item} className="flex gap-3">
                      <span aria-hidden="true" className="mt-2 size-2.5 shrink-0 rounded-sm border border-ink bg-lavender" />
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>
              </section>
            </li>
          ))}
        </ol>

        <section aria-labelledby="ideas" className="mt-16 max-w-3xl">
          <h2 id="ideas" className="text-2xl">
            Ideas, not commitments
          </h2>
          <p className="mt-2 text-muted">
            These need real demand from users before they are considered. Open an issue first. Every proposal must keep
            the safety rules.
          </p>
          <ul className="mt-4 list-disc space-y-1.5 pl-5">
            {ideas.map((idea) => (
              <li key={idea}>{idea}</li>
            ))}
          </ul>
          <p className="mt-8">
            The full roadmap, with tasks and acceptance criteria:{' '}
            <SmartLink href={repoFile('docs/ROADMAP.md')} className="link">
              docs/ROADMAP.md
            </SmartLink>
            .
          </p>
        </section>
      </Container>
    </>
  );
}
