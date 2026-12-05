/**
 * Product facts shown on the website. Every line here must match the code in the repository and the root README.
 * Change a claim here only after checking it against the code (see apps/web/README.md, "Keeping claims honest").
 */
import type { Status } from '@/components/ui';

export const steps = [
  {
    title: 'Preview',
    command: 'python run.py preview',
    text: 'Polyspan reads each tab of your Google Sheet, fills in the matching template and shows what it would do. Nothing is sent.',
  },
  {
    title: 'Send, only when enabled',
    command: 'python run.py daily --send',
    text: 'It reserves each email in its local database, sends it through your Gmail account, then marks the row in your sheet.',
  },
  {
    title: 'Refresh',
    command: 'python run.py refresh',
    text: 'It reads new replies and bounces from Gmail and updates the status column in your sheet. It never sends.',
  },
] as const;

export const features = [
  {
    title: 'Personalised templates',
    text: 'Plain-text body and subject files with `{{placeholders}}`, filled from the columns of your sheet. One template per tab.',
  },
  {
    title: 'Google Sheets',
    text: 'Each tab is a contact list. Polyspan writes a status such as `EMAIL_SENT`, `RESPONDED` or `BOUNCED` back to a status column.',
  },
  {
    title: 'Your own Gmail',
    text: 'Sends from your own account through the Gmail API, with an optional attachment (for example a resume) per tab.',
  },
  {
    title: 'Duplicate-send protection',
    text: 'Every send is reserved in the local database before Gmail is called. The same address is not emailed twice from a tab.',
  },
  {
    title: 'Preview and dry run',
    text: '`preview` shows every row and, on request, the full rendered email. Dry run is on by default.',
  },
  {
    title: 'Reply and bounce detection',
    text: 'Reads Gmail, marks replies and bounces in your sheet, and skips those people from then on.',
  },
  {
    title: 'Local SQLite history',
    text: 'Sends, replies and bounces are recorded on your computer, with schema migrations (`db status`, `db migrate`).',
  },
  {
    title: 'Daily routine',
    text: 'One command refreshes replies and bounces, prints a status report, and can send after a typed confirmation.',
  },
  {
    title: 'Open tracking (optional)',
    text: 'Off by default. Needs your own public HTTPS address, and open counts are approximate by nature.',
  },
] as const;

export const safeguards = [
  {
    title: 'Off by default',
    text: '`DRY_RUN=true` and `ENABLE_EMAIL_SENDING=false` in every example file, and also when a setting is missing.',
  },
  {
    title: 'Two independent locks',
    text: 'Nothing is sent unless `DRY_RUN=false` and `ENABLE_EMAIL_SENDING=true`. Even then, only the sending commands send.',
  },
  {
    title: 'Typed confirmation',
    text: '`daily --send` asks you to type the number to send, for example `SEND 5` (unless you add `--yes`). Anything else cancels.',
  },
  {
    title: 'Templates checked first',
    text: 'A missing template, or sample text such as `[Your Name]` left in one, stops the run before anything is sent.',
  },
  {
    title: 'Refresh before sending',
    text: 'Replies and bounces are read first. If that fails, nothing is sent.',
  },
  {
    title: 'No duplicates',
    text: 'Each email is reserved before Gmail is called. People who replied or bounced are skipped.',
  },
  {
    title: 'Last-moment re-check',
    text: 'Just before each send the row is read again. If the address or status changed, or the re-read fails, that email is not sent.',
  },
  {
    title: 'No silent retries',
    text: 'If Gmail does not confirm a send, it is marked uncertain and never retried automatically. `track uncertain` lists these.',
  },
  {
    title: 'One job at a time',
    text: 'A lock stops two Polyspan runs from working on the same data at once.',
  },
  {
    title: 'Tests cannot send',
    text: 'The test suite uses fake Gmail and Sheets services and is blocked from reading your `.env` file.',
  },
] as const;

export const statusRows: ReadonlyArray<{ area: string; status: Status; note?: string }> = [
  {
    area: 'Command-line tool: preview, sending, safeguards, reply and bounce detection, daily routine',
    status: 'working',
  },
  { area: 'Local database with schema migrations (`db status`, `db migrate`)', status: 'working' },
  {
    area: 'Template engine for the future campaign manager (`backend/domain/`)',
    status: 'tested',
    note: 'Not yet used by the sending commands.',
  },
  {
    area: 'Campaign manager application layer (`backend/application/`, `integrations/`, `jobs/`)',
    status: 'draft',
    note: 'Not used by the command-line tool.',
  },
  { area: 'Desktop application', status: 'planned', note: 'Design only.' },
  { area: 'Continuous integration for the Python code', status: 'planned' },
];

export const notYet = [
  'Polyspan does not find, search for or collect contacts. You bring your own list.',
  'There is no desktop app, web app, hosted service or account system.',
  'There are no automatic follow-up sequences.',
  'Open tracking is optional and approximate.',
  '`python run.py report` is a placeholder; use `python run.py track report`.',
] as const;
