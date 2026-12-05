import { ButtonLink, CodeBlock, Container, SectionHeading } from '@/components/ui';

const install = `git clone https://github.com/GEARdHAX/polyspan.git
cd polyspan
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1       # Linux/macOS: source .venv/bin/activate
python -m pip install -r requirements-dev.txt`;

const needs = [
  { title: 'Needs nothing', commands: 'pytest, --help, validate, db status' },
  { title: 'Needs Google sign-in', commands: 'tabs, preview, refresh, daily' },
  { title: 'Sends email (both locks open)', commands: 'send, daily --send, resend --apply' },
];

export function GetStarted() {
  return (
    <section aria-labelledby="start" className="border-y-2 border-ink bg-paper-deep py-20">
      <Container className="grid grid-cols-1 gap-12 lg:grid-cols-2 [&>*]:min-w-0">
        <div>
          <SectionHeading
            id="start"
            eyebrow="Getting started"
            title="From clone to first preview"
            intro={
              <p>
                Install Python 3.13 and Git, then set up a private Python environment. Connecting your own Google Sheet
                and Gmail takes a few more steps, which the guide walks through.
              </p>
            }
          />
          <ul className="space-y-3">
            {needs.map((need) => (
              <li key={need.title} className="rounded-lg border-2 border-ink bg-paper px-4 py-3">
                <span className="font-display font-bold">{need.title}:</span>{' '}
                <code className="text-sm">{need.commands}</code>
              </li>
            ))}
          </ul>
          <div className="mt-8">
            <ButtonLink href="/docs/getting-started/">Read the getting-started guide</ButtonLink>
          </div>
        </div>
        <div className="self-center">
          <CodeBlock label="Windows PowerShell" code={install} />
        </div>
      </Container>
    </section>
  );
}
