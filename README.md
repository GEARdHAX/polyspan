# Polyspan

[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Python 3.13](https://img.shields.io/badge/python-3.13-blue.svg)](requirements.txt)

**Polyspan** is a command-line tool that sends personalised outreach email from a Google Sheet through your own
Gmail account, then keeps the sheet up to date with what happened: sent, opened, replied, bounced.

It is built to be safe first. Nothing is sent unless two switches are turned on, every send is recorded before it
happens so a crash can never cause a duplicate, and anyone who replied or bounced is never emailed again.

> Screenshots and a short demo video are not added yet. See [Contributing](#contributing) if you would like to help.

## The problem it solves

Mail-merge add-ons can send a campaign, but they often cannot tell you reliably who bounced or replied, can
send twice after an error, and do not re-check the live sheet right before each send. Polyspan runs on your own
computer against your own Gmail and Sheet, keeps a local record of every message, and checks for replies and
bounces before it sends anything.

## Features

Every item below exists in the code; see the tests for each.

- **Sheet-driven campaigns:** each tab of one Google Spreadsheet is mapped to a template in `tab_mapping.json`.
- **Plain-text templates with strict placeholders:** `{{Name}}`-style fields are filled from the row. A blank
  value skips that row instead of sending a broken email. Your wording is never rewritten.
- **Gmail sending** with an optional PDF attachment per tab.
- **Safety locks:** `DRY_RUN` and `ENABLE_EMAIL_SENDING` must both be set deliberately before anything is sent.
- **Duplicate-send protection:** each send is reserved in a local SQLite database first. If Gmail's answer is
  unclear the message is parked as *uncertain* and is never retried automatically. An OS file lock stops two jobs
  from running at once.
- **Reply and bounce detection:** reads Gmail threads and delivery-failure notices, classifies them (human reply,
  out-of-office, automated, permanent or temporary bounce) and writes a status back to the sheet. Statuses never
  go backwards.
- **Refresh before send:** a send first refreshes replies and bounces; if that fails, nothing is sent. Each
  recipient is re-checked against the live sheet row immediately before its email.
- **Suppression across tabs:** an address that replied or bounced anywhere is skipped everywhere.
- **Optional open/click tracking** (off by default) using a small local web server. See the limits below.
- **Daily command:** `daily` refreshes, shows a dashboard, lists what is ready and what needs attention, and
  asks how many to send.
- **Extras:** `resend` (email earlier recipients again, one round at a time), `clear-bounced`, status colours in the
  sheet, Windows Task Scheduler scripts for a 15-minute background refresh.

**Honest limits.** Open tracking is approximate: mail apps prefetch images, Gmail caches them, and some clients
block them, so an "open" is not proof that a person read the message. Polyspan was developed and tested on
Windows 11 with Python 3.13; the scheduling scripts are Windows PowerShell only and other operating systems are
untested.

## How it works

```
Google Sheet ──> Polyspan (CLI) ──> Gmail API (send, read replies/bounces)
                     │  ▲
                     ▼  │
              SQLite tracking DB  ──>  status written back to the Sheet
```

Details: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Requirements

- Python 3.13 (the version the tests were run with)
- A Google account, and a Google Cloud project where you can enable the Gmail and Sheets APIs
- A Google Spreadsheet you own

## Installation

```bash
git clone https://github.com/GEARdHAX/polyspan.git
cd polyspan
python -m venv .venv
.venv\Scripts\activate          # Windows;  on Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
```

For development (tests, coverage, linter): `pip install -r requirements-dev.txt`.

## Configuration

1. Copy `.env.example` to `.env` and fill it in. **Never commit `.env`.**
2. Copy the sample templates and write your own wording:

   ```bash
   copy templates\examples\*.txt templates\        # Linux/macOS: cp templates/examples/*.txt templates/
   ```

   Your files in `templates/` are git-ignored and stay private. Real sends refuse to start while a template still
   contains sample text such as `[Your Name]`.
3. Copy `tab_mapping.example.json` to `tab_mapping.json` and put your exact tab names and column headers in it.

| Variable | Default | Meaning |
|---|---|---|
| `GOOGLE_SHEET_ID` | - | ID of your spreadsheet (the long part of its URL) |
| `GOOGLE_CREDENTIALS_FILE` | `credentials.json` | OAuth client file from Google Cloud |
| `GMAIL_TOKEN_FILE` | `token.json` | created at first sign-in |
| `RESUME_PATH` | `assets/resume.pdf` | file attached for tabs with `attach_resume` |
| `TEMPLATES_DIR` | `templates` | folder with your own templates |
| `DRY_RUN` | `true` | must be `false` to send |
| `ENABLE_EMAIL_SENDING` | `false` | must be `true` to send |
| `TRACKING_ENABLED` | `false` | open tracking (needs `TRACKING_BASE_URL`) |
| `TRACKING_CLICKS` | `true` | link tracking when tracking is enabled |
| `POLYSPAN_ENV_FILE` | `.env` | use another env file, e.g. `.env.dev` |

More tracking variables are listed in `services/tracking_settings.py`. For development copy
`.env.dev.example` to `.env.dev`; it has sending and tracking off and uses its own database. Run it with `dev.cmd`.

### Gmail and Sheets API setup

1. In the [Google Cloud Console](https://console.cloud.google.com/) create or choose a project.
2. Enable the **Gmail API** and the **Google Sheets API**.
3. Configure the OAuth consent screen. While the app is in *Testing* status, Google expires the sign-in about
   every 7 days; publishing it removes that limit.
4. Create an **OAuth client ID** of type *Desktop app* and download it as `credentials.json` into the project folder.
5. Run `python run.py validate`, then `python run.py preview`. A browser window opens once to sign in. The scopes
   requested are `gmail.send`, `gmail.readonly` (for replies and bounces) and `spreadsheets`.

### Sheet layout

Each mapped tab needs a header row with an `Email` column, a `Merge status` column (leave blank for new rows),
and one column per `{{Placeholder}}` used by that tab's template. Column order does not matter. If a header name
differs from a placeholder, map it with `field_map` in `tab_mapping.json`.

## Running

Start with the commands that cannot send:

```bash
python run.py validate        # checks files and settings
python run.py tabs            # shows the tabs and headers it finds
python run.py preview         # lists what would happen to each row; sends nothing
python run.py preview --full 1
python run.py daily           # refresh + dashboard + plan; sends nothing
```

To send, set `DRY_RUN=false` and `ENABLE_EMAIL_SENDING=true` in `.env`, then:

```bash
python run.py daily --send    # asks you to type  SEND <number>
```

### Commands

| Command | What it does |
|---|---|
| `preview` | read-only list of every row and its outcome (`--full N`, `--only "TAB:ROW"`) |
| `send` | refresh, then send every ready row (`--limit N`, `--only`) |
| `daily` | the daily routine; `--send` adds the typed confirmation, `--limit`, `--yes` |
| `refresh` | read replies/bounces and update statuses; never sends (used by the scheduled task) |
| `resend` | email earlier recipients again: `resend --tab 02 --rows 46-87 [--round N] [--apply]` |
| `clear-bounced` | clear `BOUNCED` cells that have a recorded bounce [`--apply`] |
| `replies`, `bounces` | older single-purpose checks (preview unless `--apply`) |
| `colors` | add status colours to the sheet [`--apply`] |
| `tabs`, `fix-headers`, `validate` | inspect or prepare the sheet and configuration |
| `track …` | `init`, `serve`, `ingest`, `sync`, `report`, `uncertain`, `resolve`, `test-email` |
| `report` | placeholder, not implemented yet |

Full guide with every option: [docs/daily-routine.md](docs/daily-routine.md).

## Testing

```bash
pip install -r requirements-dev.txt
python -m pytest                 # all tests
python -m pytest --cov           # with coverage
python -m ruff check .           # linter
```

Tests use fake Gmail and Sheets objects only. `conftest.py` blocks every test from reading your `.env` or
sending a real email.

## Project structure

```
run.py, main.py        command line entry points
config.py              settings (.env), safe defaults
services/              all logic: sending, ingest, status sync, tracking, locks, daily routine
templates/examples/    neutral sample templates (copy to templates/ and edit)
scripts/               Windows scheduled-task installers (plan only unless -Install)
docs/                  architecture, command guide, tracking and scheduling guides, SWoC issue drafts
tests/                 pytest suite
```

## Security notes

- Never commit `.env`, `credentials.json`, `token.json`, `data/`, `logs/` or your templates. They are git-ignored.
- `token.json` is stored as a plain file; protect your computer account.
- Report vulnerabilities privately: see [SECURITY.md](SECURITY.md).

## Contributing

Contributions are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) first; it includes our policy on AI-assisted
contributions. Please follow the [Code of Conduct](CODE_OF_CONDUCT.md). Starter issues are drafted in
[docs/swoc/](docs/swoc/README.md).

## Roadmap

See [docs/ROADMAP.md](docs/ROADMAP.md).

## License

[MIT](LICENSE) © 2026 Adarsh Arya.

## Acknowledgements

Built on the Google API client libraries, `python-dotenv`, `pytest` and `ruff`.
