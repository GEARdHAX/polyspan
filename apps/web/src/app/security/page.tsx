import { ButtonLink, Callout, Container, PageHeader } from '@/components/ui';
import { pageMetadata } from '@/lib/metadata';
import { repoFile } from '@/lib/site';

export const metadata = pageMetadata({
  title: 'Security',
  description:
    'How to report a security problem in Polyspan responsibly, what counts as one, and what never to share publicly.',
  path: '/security/',
});

const examples = [
  'any way to send email while DRY_RUN=true or ENABLE_EMAIL_SENDING=false, or to send the same message twice;',
  'a way to leak OAuth tokens, client secrets or the contents of .env (in logs, errors or output);',
  'header injection or address validation bypasses in outgoing messages;',
  'template input that executes code or reads files;',
  'the tracking server exposing data or accepting writes it should not;',
  'tests or tools that can reach real Google services or real recipients.',
];

const neverShare = [
  '.env, credentials.json, token.json or any OAuth client secret or token;',
  'the contents of data/ (the tracking database holds recipient addresses and event history) or logs/;',
  'your real email templates, spreadsheet IDs, recipient addresses or tracking URLs.',
];

export default function Security() {
  return (
    <>
      <PageHeader
        eyebrow="Security"
        title="Report security problems privately"
        intro={
          <p>
            Polyspan sends real email from real accounts, so security reports matter. Please never post vulnerability
            details in a public issue, pull request or discussion.
          </p>
        }
      />
      <Container className="py-16">
        <div className="prose-ps">
          <h2 className="!mt-0">How to report</h2>
          <p>
            The reporting process is defined in <code>SECURITY.md</code> in the repository, which is always the current
            source. Follow the private channel listed there.
          </p>
          <Callout title="If no private channel is listed yet">
            <p>
              Do not post details anywhere public. Open an issue titled &ldquo;Security contact request&rdquo; that
              contains no technical details, and wait for the maintainer to give you a private way to send the report.
            </p>
          </Callout>
          <p>
            Include a description, the affected file or command, steps to reproduce, and the impact you see. Polyspan is
            a volunteer project: reports are acknowledged and confirmed issues fixed as soon as reasonably possible, but
            there is no fixed timeline.
          </p>

          <h2>What counts as a security problem</h2>
          <p>Examples (not a complete list):</p>
          <ul>
            {examples.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>

          <h2>What never to share publicly</h2>
          <ul>
            {neverShare.map((item) => (
              <li key={item}>{item}</li>
            ))}
          </ul>
          <p>If you find that a secret was committed to the repository, report it privately so it can be rotated.</p>

          <h2>Responsible disclosure</h2>
          <p>
            Please allow reasonable time for a fix before you disclose a problem, and do not access, modify or delete
            data that is not yours while testing. Test with fake services or your own throw-away accounts.
          </p>
          <p>
            Polyspan has no tagged releases yet. Security fixes are made on the default branch; please report issues
            against the latest commit.
          </p>
        </div>
        <div className="mt-10 flex flex-wrap gap-4">
          <ButtonLink href={repoFile('SECURITY.md')}>Read SECURITY.md</ButtonLink>
          <ButtonLink href={repoFile('PRIVACY.md')} variant="secondary">
            Privacy policy
          </ButtonLink>
        </div>
      </Container>
    </>
  );
}
