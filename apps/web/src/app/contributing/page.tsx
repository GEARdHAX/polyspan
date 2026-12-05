import { ButtonLink, Callout, Card, CodeBlock, Container, PageHeader, SmartLink } from '@/components/ui';
import { pageMetadata } from '@/lib/metadata';
import { repoFile } from '@/lib/site';

export const metadata = pageMetadata({
  title: 'Contributing',
  description:
    'How to contribute to Polyspan: set up the Python project, run the tests, pick a good first issue and open a pull request.',
  path: '/contributing/',
});

const journey = [
  { title: 'Explore', text: 'Read the README and the architecture document.' },
  { title: 'Set up', text: 'Clone your fork and install the development tools.' },
  { title: 'Run the tests', text: 'python -m pytest should pass before you change anything.' },
  { title: 'Pick a task', text: 'Start with a good first issue, or browse the task directory by level.' },
  { title: 'Get assigned', text: 'Comment on the issue and wait to be assigned, so two people do not do the same work.' },
  { title: 'Open a pull request', text: 'Fill in the template and describe how you tested it.' },
];

const kinds = [
  {
    title: 'Documentation',
    text: 'Clearer set-up steps, a troubleshooting entry, a fixed link. Check every command you document on a fresh clone.',
    tone: 'lavender' as const,
  },
  {
    title: 'Tests',
    text: 'Regression tests with fake Gmail and Sheets services, and tests for the untested backend draft (roadmap Phase 1).',
    tone: 'lime' as const,
  },
  {
    title: 'Code',
    text: 'Fixes and features from the task directory. Changes near sending or duplicate prevention get extra review.',
    tone: 'paper' as const,
  },
];

export default function Contributing() {
  return (
    <>
      <PageHeader
        eyebrow="Contributing"
        title="Help Pounce do less, better"
        intro={
          <p>
            Polyspan welcomes contributors of every experience level, from a first documentation fix to the desktop
            application. You do not need a Google account: the tests use fake Gmail and Sheets services.
          </p>
        }
      />

      <Container className="space-y-20 py-16">
        <section aria-labelledby="journey">
          <h2 id="journey" className="text-3xl">
            Your first contribution in six steps
          </h2>
          <ol className="mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {journey.map((step, index) => (
              <li key={step.title} className="rounded-xl border-2 border-ink bg-paper p-5 shadow-hard">
                <p className="font-mono text-sm font-semibold">Step {index + 1}</p>
                <h3 className="mt-1 text-xl">{step.title}</h3>
                <p className="mt-1.5 text-muted">{step.text}</p>
              </li>
            ))}
          </ol>
        </section>

        <section aria-labelledby="setup" className="grid grid-cols-1 gap-10 lg:grid-cols-2 [&>*]:min-w-0">
          <div className="prose-ps">
            <h2 id="setup" className="!mt-0 text-3xl">
              Set up the Python project
            </h2>
            <p>
              You need Git and Python 3.13. Fork the repository on GitHub, then clone your fork and install the
              development tools.
            </p>
            <CodeBlock
              label="Terminal"
              code={`git clone https://github.com/<your-username>/polyspan.git
cd polyspan
python -m venv .venv
.venv\\Scripts\\activate          # Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt`}
            />
            <p>
              Keep the safety locks closed while you develop: <code>DRY_RUN=true</code> and{' '}
              <code>ENABLE_EMAIL_SENDING=false</code> (the defaults). For hand testing, copy{' '}
              <code>.env.dev.example</code> to <code>.env.dev</code>, or point <code>POLYSPAN_HOME</code> at a separate
              folder.
            </p>
          </div>
          <div className="prose-ps">
            <h2 id="tests" className="!mt-0 text-3xl">
              Run the tests and the linter
            </h2>
            <CodeBlock
              label="Terminal"
              code={`python -m pytest                 # all tests
python -m pytest -k migrations   # tests by name
python -m pytest --cov           # with coverage
python -m ruff check .           # lint the whole repository`}
            />
            <p>
              The test configuration stops every test from reading your <code>.env</code> and from sending email. Do
              not weaken it. Your change must not add new Ruff findings.
            </p>
          </div>
        </section>

        <section aria-labelledby="kinds">
          <h2 id="kinds" className="text-3xl">
            Ways to contribute
          </h2>
          <ul className="mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {kinds.map((kind) => (
              <Card as="li" key={kind.title} tone={kind.tone} className="p-5">
                <h3 className="text-xl">{kind.title}</h3>
                <p className="mt-1.5">{kind.text}</p>
              </Card>
            ))}
          </ul>
        </section>

        <section aria-labelledby="rules" className="prose-ps">
          <h2 id="rules" className="!mt-0 text-3xl">
            Before you open a pull request
          </h2>
          <ul>
            <li>
              Read the full <SmartLink href={repoFile('CONTRIBUTING.md')}>contributing guide</SmartLink>. It covers
              branch names, commit messages, reviews and regression tests.
            </li>
            <li>
              <strong>AI tools are allowed, but you are responsible for every line.</strong> Review, test and understand
              all of it, and write issue comments and replies in your own words.
            </li>
            <li>One task at a time. Keep each pull request about one thing.</li>
            <li>
              Keep discussion public, in issues and pull requests, and give maintainers at least three working days to
              respond.
            </li>
            <li>Never commit secrets or personal data, and never send real email or call real Google APIs in tests.</li>
            <li>
              Follow the <SmartLink href={repoFile('CODE_OF_CONDUCT.md')}>Code of Conduct</SmartLink>.
            </li>
          </ul>
          <Callout title="Safety rules are not negotiable">
            <p>
              Proposals that weaken a safety rule are not accepted: the locks stay closed by default, nobody is emailed
              twice, and an unclear send is never retried silently.
            </p>
          </Callout>
        </section>

        <div className="flex flex-wrap gap-4">
          <ButtonLink href={repoFile('docs/contributors/GOOD_FIRST_ISSUES.md')}>Good first issues</ButtonLink>
          <ButtonLink href={repoFile('docs/contributors/README.md')} variant="secondary">
            Task directory
          </ButtonLink>
          <ButtonLink href={repoFile('CONTRIBUTING.md')} variant="secondary">
            Contributing guide
          </ButtonLink>
        </div>
      </Container>
    </>
  );
}
