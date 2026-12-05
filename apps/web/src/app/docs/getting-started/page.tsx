import type { ReactNode } from 'react';
import { Callout, CodeBlock, Container, PageHeader, SmartLink } from '@/components/ui';
import { pageMetadata } from '@/lib/metadata';
import { repoFile } from '@/lib/site';

export const metadata = pageMetadata({
  title: 'Getting started',
  description:
    'Install the Polyspan command-line tool, connect your own Google Sheet and Gmail account, and preview your first personalised emails safely.',
  path: '/docs/getting-started/',
});

const toc = [
  { id: 'prerequisites', label: 'Prerequisites' },
  { id: 'install', label: 'Install' },
  { id: 'safe-commands', label: 'First safe commands' },
  { id: 'settings', label: 'Create your settings' },
  { id: 'google', label: 'Connect Google' },
  { id: 'sheet', label: 'Prepare your sheet' },
  { id: 'templates', label: 'Map tabs and write templates' },
  { id: 'preview', label: 'Preview before sending' },
  { id: 'sending', label: 'When you are ready to send' },
  { id: 'next', label: 'Next steps' },
];

function Step({ id, n, title, children }: { id: string; n: number; title: string; children: ReactNode }) {
  return (
    <section aria-labelledby={id} className="scroll-mt-24">
      <h2 id={id} className="flex items-center gap-3 text-2xl sm:text-3xl">
        <span
          aria-hidden="true"
          className="grid size-10 shrink-0 place-items-center rounded-lg border-2 border-ink bg-lime text-xl"
        >
          {n}
        </span>
        <span>{title}</span>
      </h2>
      <div className="prose-ps mt-4">{children}</div>
    </section>
  );
}

export default function GettingStarted() {
  return (
    <>
      <PageHeader
        eyebrow="Getting started"
        title="Install Polyspan and preview your first emails"
        intro={
          <p>
            Polyspan is a command-line tool. This guide takes you from a fresh clone to a preview of real emails built
            from your own sheet. Nothing is sent at any point in this guide.
          </p>
        }
      />
      <Container className="grid grid-cols-1 gap-12 py-16 lg:grid-cols-[220px_1fr] [&>*]:min-w-0">
        <nav aria-label="On this page" className="lg:sticky lg:top-24 lg:self-start">
          <p className="font-display font-bold">On this page</p>
          <ol className="mt-3 space-y-1.5 text-sm">
            {toc.map((item) => (
              <li key={item.id}>
                <a href={`#${item.id}`} className="link">
                  {item.label}
                </a>
              </li>
            ))}
          </ol>
        </nav>

        <div className="space-y-16">
          <Step id="prerequisites" n={1} title="Prerequisites">
            <ul>
              <li>
                <strong>Python 3.13</strong> (the version the tests run with) and <strong>Git</strong>.
              </li>
              <li>That is all for running the tests. No Google account is needed to explore the code or to contribute.</li>
              <li>
                To send real email you will later need a Google account and your own Google Cloud OAuth client (step
                5).
              </li>
            </ul>
            <Callout title="Platforms">
              <p>
                Polyspan is developed and tested on Windows. The commands for Linux and macOS are standard Python and
                the code supports them, but those platforms are not yet tested automatically.
              </p>
            </Callout>
          </Step>

          <Step id="install" n={2} title="Get the code and install it">
            <div className="grid gap-4">
              <CodeBlock
                label="Windows (PowerShell)"
                code={`git clone https://github.com/GEARdHAX/polyspan.git
cd polyspan
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
python -m pip install -r requirements-dev.txt`}
              />
              <CodeBlock
                label="Linux / macOS"
                code={`git clone https://github.com/GEARdHAX/polyspan.git
cd polyspan
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt`}
              />
            </div>
            <ul>
              <li>
                <code>git clone</code> downloads the project.
              </li>
              <li>
                <code>venv</code> creates a private Python environment in <code>.venv</code>, so nothing is installed
                system-wide. Activating it makes <code>python</code> use that environment.
              </li>
              <li>
                <code>pip install</code> installs the dependencies listed in the requirements files.
              </li>
            </ul>
            <p>
              <strong>PowerShell says running scripts is disabled?</strong> Allow local scripts for your user once, then
              activate again:
            </p>
            <CodeBlock
              label="PowerShell"
              code={`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
.\\.venv\\Scripts\\Activate.ps1`}
            />
          </Step>

          <Step id="safe-commands" n={3} title="Run the first safe commands">
            <p>None of these sign in to Google or send anything.</p>
            <CodeBlock
              label="Terminal"
              code={`python -m pytest           # the test suite, with fake Gmail and Sheets services
python run.py --help       # lists every command
python run.py validate     # checks your configuration and shows the two safety locks
python run.py db status    # shows the local database version (works offline)`}
            />
            <p>
              On a fresh clone, <code>validate</code> reports that <code>GOOGLE_SHEET_ID</code>,{' '}
              <code>credentials.json</code>, <code>token.json</code> and the resume file are missing. That is expected:
              nothing is configured yet.
            </p>
            <div className="overflow-x-auto rounded-xl border-2 border-ink">
              <table className="w-full border-collapse text-left text-sm [&_code]:whitespace-nowrap">
                <caption className="sr-only">Which commands need Google, and which send email</caption>
                <thead className="bg-paper-deep">
                  <tr>
                    <th scope="col" className="border-b-2 border-ink px-3 py-2">Needs nothing</th>
                    <th scope="col" className="border-b-2 border-ink px-3 py-2">Needs Google sign-in</th>
                    <th scope="col" className="border-b-2 border-ink px-3 py-2">
                      Sends email (only with both locks open)
                    </th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td className="px-3 py-2 align-top">
                      <code>pytest</code>, <code>--help</code>, <code>validate</code>, <code>db status</code>
                    </td>
                    <td className="px-3 py-2 align-top">
                      <code>tabs</code>, <code>preview</code>, <code>refresh</code>, <code>daily</code>
                    </td>
                    <td className="px-3 py-2 align-top">
                      <code>send</code>, <code>daily --send</code>, <code>resend --apply</code>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </Step>

          <Step id="settings" n={4} title="Create your settings">
            <p>
              Copy <code>.env.example</code> to <code>.env</code> and set <code>GOOGLE_SHEET_ID</code>, the long ID in
              your sheet&rsquo;s URL. Leave the two safety locks as they are.
            </p>
            <div className="overflow-x-auto rounded-xl border-2 border-ink">
              <table className="w-full border-collapse text-left text-sm [&_code]:whitespace-nowrap">
                <caption className="sr-only">Settings in the .env file</caption>
                <thead className="bg-paper-deep">
                  <tr>
                    <th scope="col" className="border-b-2 border-ink px-3 py-2">Setting</th>
                    <th scope="col" className="border-b-2 border-ink px-3 py-2">Meaning</th>
                    <th scope="col" className="border-b-2 border-ink px-3 py-2">Default</th>
                  </tr>
                </thead>
                <tbody className="[&_td]:px-3 [&_td]:py-2 [&_td]:align-top [&_tr]:border-b [&_tr]:border-ink/20">
                  <tr><td><code>GOOGLE_SHEET_ID</code></td><td>The spreadsheet to read</td><td>none</td></tr>
                  <tr><td><code>GOOGLE_CREDENTIALS_FILE</code></td><td>Your OAuth client file</td><td><code>credentials.json</code></td></tr>
                  <tr><td><code>GMAIL_TOKEN_FILE</code></td><td>Created automatically at first sign-in</td><td><code>token.json</code></td></tr>
                  <tr><td><code>RESUME_PATH</code></td><td>File attached on tabs with <code>&quot;attach_resume&quot;: true</code></td><td><code>assets/resume.pdf</code></td></tr>
                  <tr><td><code>TEMPLATES_DIR</code></td><td>Folder with your templates</td><td><code>templates</code></td></tr>
                  <tr><td><code>DRY_RUN</code></td><td>Safety lock 1. <code>true</code> means nothing is sent</td><td><code>true</code></td></tr>
                  <tr><td><code>ENABLE_EMAIL_SENDING</code></td><td>Safety lock 2. <code>false</code> means nothing is sent</td><td><code>false</code></td></tr>
                </tbody>
              </table>
            </div>
            <ul>
              <li>
                Tracking settings (<code>TRACKING_*</code>) are optional and off by default. See the{' '}
                <SmartLink href={repoFile('docs/tracking-setup.md')}>tracking guide</SmartLink>.
              </li>
              <li>
                <strong>Where your files live (optional).</strong> By default, <code>.env</code>,{' '}
                <code>credentials.json</code>, <code>token.json</code>, your templates, <code>tab_mapping.json</code>,{' '}
                <code>data/</code> and <code>logs/</code> live in the project folder. Set <code>POLYSPAN_HOME</code> to
                keep them in another folder; relative paths in your settings are then resolved against that folder.
              </li>
              <li>
                <strong>Development setup:</strong> copy <code>.env.dev.example</code> to <code>.env.dev</code> (sending
                and tracking off), then run commands through <code>dev.cmd</code>, for example{' '}
                <code>dev.cmd preview</code>. On other systems, set <code>POLYSPAN_ENV_FILE=.env.dev</code> instead.
              </li>
            </ul>
            <CodeBlock
              label="POLYSPAN_HOME (optional)"
              code={`# PowerShell, current window only
$env:POLYSPAN_HOME = "C:\\Users\\you\\Polyspan"
# Linux / macOS, current shell only
export POLYSPAN_HOME="$HOME/Polyspan"`}
            />
          </Step>

          <Step id="google" n={5} title="Connect your own Google account">
            <p>
              Polyspan has no shared Google app. You create an OAuth client in your own Google Cloud project, and you
              download <code>credentials.json</code> yourself.
            </p>
            <ol>
              <li>
                In the <SmartLink href="https://console.cloud.google.com/">Google Cloud console</SmartLink>, create a
                project.
              </li>
              <li>
                Enable the <strong>Gmail API</strong> and the <strong>Google Sheets API</strong>.
              </li>
              <li>
                Configure the <strong>OAuth consent screen</strong> (External, Testing), and add your own Google
                account as a test user.
              </li>
              <li>
                Create an <strong>OAuth client ID</strong> of type <strong>Desktop app</strong>, download the JSON file
                and save it as <code>credentials.json</code> in your Polyspan home.
              </li>
              <li>
                Run <code>python run.py tabs</code>. A browser window asks you to sign in, and{' '}
                <code>token.json</code> is created automatically.
              </li>
            </ol>
            <p>Permissions Polyspan requests:</p>
            <ul>
              <li>send email;</li>
              <li>read and write your spreadsheets (to write statuses);</li>
              <li>read Gmail (to detect replies and bounces).</li>
            </ul>
            <p>
              In Testing mode, Google ends the sign-in after <strong>7 days</strong>. Run{' '}
              <code>python run.py tabs</code> again to sign in.
            </p>
            <Callout tone="warning" title="Keep these files private">
              <p>
                <code>credentials.json</code> and <code>token.json</code> are git-ignored. Never commit or share them.
              </p>
            </Callout>
          </Step>

          <Step id="sheet" n={6} title="Prepare your sheet">
            <p>Each tab is one contact list and needs:</p>
            <ul>
              <li>a header row;</li>
              <li>a column with the email address;</li>
              <li>
                a status column (<code>Merge status</code> by default), which Polyspan fills in;
              </li>
              <li>one column for each placeholder your template uses.</li>
            </ul>
            <div className="overflow-x-auto rounded-xl border-2 border-ink">
              <table className="w-full border-collapse text-left text-sm [&_code]:whitespace-nowrap">
                <caption className="sr-only">An example sheet tab</caption>
                <thead className="bg-paper-deep">
                  <tr>
                    <th scope="col" className="border-b-2 border-ink px-3 py-2">Name</th>
                    <th scope="col" className="border-b-2 border-ink px-3 py-2">Email</th>
                    <th scope="col" className="border-b-2 border-ink px-3 py-2">Company_Name</th>
                    <th scope="col" className="border-b-2 border-ink px-3 py-2">Merge status</th>
                  </tr>
                </thead>
                <tbody>
                  <tr className="[&_td]:px-3 [&_td]:py-2">
                    <td>Alex</td>
                    <td>alex@example.com</td>
                    <td>Example Ltd</td>
                    <td>
                      <em>(filled in by Polyspan)</em>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
            <p>
              A placeholder like <code>{'{{Company_Name}}'}</code> matches the column with the same name. Case, spaces
              and underscores are ignored.
            </p>
          </Step>

          <Step id="templates" n={7} title="Map your tabs and write your templates">
            <ul>
              <li>
                Copy <code>tab_mapping.example.json</code> to <code>tab_mapping.json</code>. For each tab (use its{' '}
                <strong>exact</strong> name), set the template, the email column header and whether to attach the
                resume.
              </li>
              <li>
                Copy the samples from <code>templates/examples/</code> into <code>templates/</code>, then edit them.
              </li>
              <li>
                Each template is two files: <code>&lt;name&gt;.txt</code> (the body) and{' '}
                <code>&lt;name&gt;_subject.txt</code>.
              </li>
              <li>
                Polyspan <strong>refuses to send</strong> while a template still contains sample text such as{' '}
                <code>[Your Name]</code>.
              </li>
            </ul>
          </Step>

          <Step id="preview" n={8} title="Preview before sending">
            <p>A preview reads your sheet and templates and shows what would happen. It never sends an email.</p>
            <CodeBlock
              label="Terminal"
              code={`python run.py preview            # every row and what would happen to it
python run.py preview --full 1   # also print the full email for the first row of each tab`}
            />
          </Step>

          <Step id="sending" n={9} title="When you are ready to send">
            <p>
              Sending is off until you open <strong>both</strong> safety locks in your <code>.env</code>:{' '}
              <code>DRY_RUN=false</code> and <code>ENABLE_EMAIL_SENDING=true</code>. Even then, only the sending
              commands send.
            </p>
            <CodeBlock
              label="Terminal"
              code={`python run.py daily              # refresh replies and bounces, then a report; sends nothing
python run.py daily --send       # the same, then asks you to type, for example, SEND 5`}
            />
            <Callout tone="warning" title="One command to know about">
              <p>
                <code>python run.py send</code> sends every ready row with no typed confirmation. Prefer{' '}
                <code>python run.py daily --send</code>.
              </p>
            </Callout>
            <p>
              Read the <SmartLink href={repoFile('docs/daily-routine.md')}>daily routine guide</SmartLink> before you
              enable sending. It lists every command and option.
            </p>
          </Step>

          <Step id="next" n={10} title="Next steps">
            <ul>
              <li>
                <SmartLink href={repoFile('docs/daily-routine.md')}>Daily routine and command reference</SmartLink>
              </li>
              <li>
                <SmartLink href={repoFile('docs/tracking-setup.md')}>Optional open and click tracking</SmartLink>
              </li>
              <li>
                <SmartLink href={repoFile('docs/refresh-task.md')}>Scheduled refresh on Windows</SmartLink>
              </li>
              <li>
                <SmartLink href="/docs/">All documentation</SmartLink>
              </li>
            </ul>
          </Step>
        </div>
      </Container>
    </>
  );
}
