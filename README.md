<div align="center">

<h1>
  <img src="assets/brand-white-bg.png" alt="Polyspan" width="520">
</h1>

### Too lazy to handle cold outreach? Good. Pounce isn't.

**Bring your contacts in a Google Sheet. Polyspan sends personalised emails from your own Gmail account, refuses to
email the same person twice, and keeps track of replies and bounces. Nothing is sent until you turn sending on.**

[![License: MIT](https://img.shields.io/badge/license-MIT-C7F464?labelColor=171717)](LICENSE)
[![Python 3.13](https://img.shields.io/badge/python-3.13-B9A5FF?labelColor=171717)](requirements.txt)
[![Status: in development](https://img.shields.io/badge/status-in%20development-F8F7F2?labelColor=171717)](#-project-status)

[Website](https://polyspan-beta.vercel.app) · [Quick start](#-quick-start) · [Safety](#-safety-by-design) · [Documentation](#-documentation) ·
[Contributing](#-contributing) · [Roadmap](#-roadmap)

</div>

> [!NOTE]
> **Is it ready?** Polyspan is a **command-line tool** that works today and is covered by automated tests. You need
> to be comfortable with a terminal and with creating your own Google API credentials.
> There is **no desktop app yet**, and the planned campaign manager is an untested draft.
> See [Project status](#-project-status).

---

## 🤔 Why Polyspan?

Personalised outreach from a spreadsheet sounds simple until you do it by hand every day:

| The chore | What Polyspan does |
|---|---|
| Copying names and details into every email | Fills `{{placeholders}}` in your templates from the columns of your sheet |
| Keeping track of who you already emailed | Records every send in a local database and writes a status into your sheet |
| Accidentally emailing someone twice | Blocks a second email to the same address from the same tab |
| Checking your inbox for replies and bounces | Detects replies and bounces in Gmail and updates the status in your sheet |
| Being afraid to press "send" | Lets you preview every email first; real sending needs two settings **and** a sending command |

You keep your contacts in your own Google Sheet. Polyspan does **not** find, search for or collect contacts. It works
with the list you bring.

---

## 🔄 How it works

```mermaid
flowchart LR
    S["📄 Google Sheet<br/>your contacts"] -->|rows| P["🐱 Polyspan CLI<br/>python run.py"]
    T["✉️ Your templates<br/>templates/*.txt"] --> P
    P -->|preview| Y["You review<br/>nothing is sent"]
    P -->|"send (only when enabled)"| G["📨 Gmail API<br/>your account"]
```

1. **Preview.** Polyspan reads each tab of your sheet, fills in the matching template and shows you what it would do.
2. **Send** (only when you have enabled it). It reserves each email in its local database, sends it through Gmail,
   then marks the row in your sheet.
3. **Refresh.** It reads new replies and bounces from Gmail and updates the status in your sheet.

```mermaid
flowchart LR
    G["📨 Gmail<br/>replies, bounces"] -->|refresh| P["🐱 Polyspan"]
    P <-->|"history, send reservations"| D[("🗄️ Local SQLite<br/>data/tracking.db")]
    P -->|"status: EMAIL_SENT, RESPONDED, BOUNCED …"| S["📄 Google Sheet<br/>Merge status column"]
```

The local SQLite database is the record of what was sent. Your sheet shows the same information where you work.

---

## ✨ Features

| | Feature | Details |
|---|---|---|
| ✉️ | **Personalised templates** | Plain-text body and subject files with `{{placeholders}}`; one template per tab |
| 📄 | **Google Sheets** | Each tab is a contact list; statuses are written back to a status column |
| 📨 | **Gmail** | Sends from your own account, with an optional attachment (for example a resume) per tab |
| 🛡️ | **Duplicate-send protection** | Every send is reserved locally before Gmail is called; the same address is not emailed twice from a tab |
| 👀 | **Preview and dry run** | `preview` shows every row and the full rendered email; dry run is on by default |
| ↩️ | **Reply and bounce detection** | Reads Gmail and marks replies and bounces in your sheet; people who replied or bounced are skipped |
| 🗄️ | **Local SQLite history** | Sends, replies and bounces, with schema migrations (`db status`, `db migrate`) |
| 📅 | **Daily routine** | One command for refresh, status report and a typed-confirmation send |
| 📊 | **Open tracking** *(optional, off by default)* | Needs your own public HTTPS address. Open counts are **approximate** by nature. [Guide](docs/tracking-setup.md) |

---

## 🚀 Quick start

### 1. Prerequisites

- **Python 3.13** (the version the tests run with) and **Git**.
- That is all for running the tests. **No Google account is needed** to explore the code or to contribute.
- To send real email you will later need a Google account and your own Google Cloud OAuth client
  (see [First run and configuration](#-first-run-and-configuration)).

> [!NOTE]
> Polyspan is developed and tested on **Windows**. The commands for Linux and macOS are standard Python and the code
> supports them, but those platforms are not yet tested automatically.

### 2. Get the code and install it

<table>
<tr><th>Windows (PowerShell)</th><th>Linux / macOS</th></tr>
<tr><td>

```powershell
git clone https://github.com/GEARdHAX/polyspan.git
cd polyspan
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
```

</td><td>

```bash
git clone https://github.com/GEARdHAX/polyspan.git
cd polyspan
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
```

</td></tr>
</table>

What these commands do:
- `git clone` downloads the project.
- `venv` creates a private Python environment in `.venv`, so nothing is installed system-wide.
- Activating it makes `python` use that environment.
- `pip install` installs the dependencies listed in the requirements files.

<details>
<summary>PowerShell says running scripts is disabled?</summary>

Allow local scripts for your user once, then activate again:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
.\.venv\Scripts\Activate.ps1
```

</details>

### 3. Run the safe commands

None of these sign in to Google or send anything.

```bash
python -m pytest           # runs the test suite with fake Gmail and Sheets services
python run.py --help       # lists every command
python run.py validate     # checks your configuration and shows the two safety locks
python run.py db status    # shows the local database version (works offline)
```

On a fresh clone, `validate` reports that `GOOGLE_SHEET_ID`, `credentials.json`, Google sign-in and the resume file
are missing. That is expected: nothing is configured yet.

### 4. What needs Google

| Needs nothing | Needs Google sign-in | Sends email (only with both safety locks open) |
|---|---|---|
| `pytest`, `--help`, `validate`, `db status` | `tabs`, `preview`, `refresh`, `daily` | `send`, `daily --send`, `resend --apply` |

Ready to connect your own sheet? Continue with [First run and configuration](#-first-run-and-configuration).

---

## 🔧 First run and configuration

Do these once. Each step has more detail in the collapsible section below it.

**1. Create your settings file.** Copy `.env.example` to `.env` and set `GOOGLE_SHEET_ID`, the long ID in your sheet's
URL. Leave the two safety locks as they are.

<details>
<summary>All settings in <code>.env</code></summary>

| Setting | Meaning | Default |
|---|---|---|
| `GOOGLE_SHEET_ID` | The spreadsheet to read | none |
| `GOOGLE_CREDENTIALS_FILE` | Your OAuth client file | `credentials.json` |
| `GMAIL_TOKEN_FILE` | Profile identifier only. Keep this path stable | `token.json` |
| `RESUME_PATH` | File attached on tabs with `"attach_resume": true` | `assets/resume.pdf` |
| `TEMPLATES_DIR` | Folder with your templates | `templates` |
| `DRY_RUN` | Safety lock 1. `true` means nothing is sent | `true` |
| `ENABLE_EMAIL_SENDING` | Safety lock 2. `false` means nothing is sent | `false` |

- Tracking settings (`TRACKING_*`) are optional and off by default. See the
  [tracking guide](docs/tracking-setup.md).
- **Development setup:** copy `.env.dev.example` to `.env.dev` (sending and tracking off), then run commands through
  `dev.cmd`, for example `dev.cmd preview`. On other systems, set `POLYSPAN_ENV_FILE=.env.dev` instead.

</details>

**2. Choose where your files live** (optional). By default, `.env`, `credentials.json`, your templates,
`tab_mapping.json`, `data/` and `logs/` live in the project folder. Set `POLYSPAN_HOME` to keep them in another
folder.

<details>
<summary>Setting <code>POLYSPAN_HOME</code></summary>

```powershell
$env:POLYSPAN_HOME = "C:\Users\you\Polyspan"   # PowerShell, current window only
```

```bash
export POLYSPAN_HOME="$HOME/Polyspan"          # Linux / macOS, current shell only
```

Relative paths in your settings are resolved against this folder, not against the folder you run the command from.
Scheduled tasks and manual runs therefore use the same files.

</details>

**3. Create your own Google OAuth client.** Polyspan has no shared Google app. You create the client in your own
Google Cloud project, and you download `credentials.json` yourself.

<details>
<summary>Google Cloud steps</summary>

1. In the [Google Cloud console](https://console.cloud.google.com/), create a project.
2. Enable the **Gmail API** and the **Google Sheets API**.
3. Configure the **OAuth consent screen** (External, Testing), and add your own Google account as a test user.
4. Create an **OAuth client ID** of type **Desktop app**, download the JSON file and save it as `credentials.json`
   in your Polyspan home.
5. Run `python run.py tabs`. Sign in through the browser. Python saves refresh credentials in Windows Credential Manager.

Permissions Polyspan requests:
- send email;
- read and write your spreadsheets (to write statuses);
- read Gmail (to detect replies and bounces).

In Testing mode, Google ends the sign-in after **7 days**. For a revoked or expired grant,
run `python run.py sign-out` and sign in again.

**Upgrading from token.json on Windows**

Existing files are ignored and never copied or deleted. Sign in once through the desktop app
or use `python run.py replies` (preview) to grant the read permission needed by scheduled refresh.
Use the same Windows user, Polyspan home and `GMAIL_TOKEN_FILE` setting as the scheduled task.
After verifying the new sign-in, remove any old plaintext token files yourself, including copies
in previous installations. Until removed, those files still contain sensitive credentials.

Keep `credentials.json` in place. It supplies the OAuth client secret during refresh.
The access token stays in memory. If Windows Credential Manager is unavailable, Google operations
fail without a file fallback. Other operating systems can run the offline tests.
Use `python run.py sign-out` to remove the local saved sign-in. This does not revoke access at Google.

`credentials.json` and `token.json` are git-ignored. Never commit or share them.

</details>

**4. Prepare your sheet.** Each tab is one contact list and needs:
- a header row;
- a column with the email address;
- a status column (`Merge status` by default), which Polyspan fills in;
- one column for each placeholder your template uses.

| Name | Email | Company_Name | Merge status |
|---|---|---|---|
| Alex | alex@example.com | Example Ltd | *(filled in by Polyspan)* |

A placeholder like `{{Company_Name}}` matches the column with the same name. Case, spaces and underscores are
ignored.

**5. Map your tabs.** Copy `tab_mapping.example.json` to `tab_mapping.json`. For each tab (use its **exact** name),
set the template, the email column header and whether to attach the resume.

**6. Write your templates.**
- Copy the samples from `templates/examples/` into `templates/`, then edit them.
- Each template is two files: `<name>.txt` (the body) and `<name>_subject.txt`.
- Polyspan **refuses to send** while a template still contains sample text such as `[Your Name]`.

**7. Preview.**

```bash
python run.py preview            # every row and what would happen to it
python run.py preview --full 1   # also print the full email for the first row of each tab
```

When the preview looks right, read [Safety by design](#-safety-by-design) and the
[daily routine guide](docs/daily-routine.md) before you enable sending.

<details>
<summary>Common commands</summary>

| Command | What it does |
|---|---|
| `python run.py daily` | Refreshes replies and bounces, updates the sheet and prints a report. Sends nothing. |
| `python run.py daily --send` | The same, then asks you to type how many to send (for example `SEND 5`) |
| `python run.py refresh` | Reads new replies and bounces and updates the sheet. Never sends. |
| `python run.py track report` | Totals: sent, delivered, replies, bounces, opens |
| `python run.py track uncertain` | Lists sends Gmail did not confirm, so you can check your Sent folder |

The full list, with every option: [docs/daily-routine.md](docs/daily-routine.md).

</details>

---

## 🔐 Safety by design

Polyspan sends real email from your account, so it is built to fail safe.

| Safeguard | What it means |
|---|---|
| **Off by default** | `DRY_RUN=true` and `ENABLE_EMAIL_SENDING=false` in every example file, and also when a setting is missing |
| **Two independent locks** | Nothing is sent unless `DRY_RUN=false` **and** `ENABLE_EMAIL_SENDING=true`. Even then, only the sending commands send. |
| **Typed confirmation** | `daily --send` asks you to type the number to send (unless you add `--yes`). Anything else cancels. |
| **Templates checked first** | A missing template, or sample text left in one, stops the run before anything is sent |
| **Refresh before sending** | Replies and bounces are read first. If that fails, nothing is sent. |
| **No duplicates** | Each email is reserved in the local database before Gmail is called. The same address is not emailed twice from a tab, and people who replied or bounced are skipped. |
| **Last-moment re-check** | Just before each send, the row is read again. If the address or status changed, or the re-read fails, that email is not sent. |
| **No silent retries** | If Gmail does not confirm a send, it is marked **uncertain** and never retried automatically. `track uncertain` lists these so you can check. |
| **One job at a time** | A lock stops two Polyspan runs from working on the same data at once |
| **Tests cannot send** | The test suite uses fake Gmail and Sheets services and is blocked from reading your `.env` |

> [!WARNING]
> `python run.py send` sends **every** ready row with no typed confirmation. Prefer `python run.py daily --send`.

---

<a name="current-development-status"></a>

## 📍 Project status

| Area | Status |
|---|---|
| Command-line tool: preview, sending, safeguards, reply and bounce detection, daily routine, `resend`, `clear-bounced` | ✅ Working and tested |
| Local database with schema migrations (`db status`, `db migrate`) | ✅ Working and tested |
| Template engine for the future campaign manager (`backend/domain/`) | ✅ Tested; not yet used by the sending commands |
| Campaign manager application layer (`backend/application/`, `integrations/`, `jobs/`) | 🧪 Drafted, **untested**; not used by the CLI |
| Desktop application | 📝 Planned (design only); **no code exists** |
| Project website (`apps/web`) | ✅ Live as a beta at [polyspan-beta.vercel.app](https://polyspan-beta.vercel.app); built as a static site and checked in CI |
| Continuous integration for the Python code | 📝 Planned |

Known gaps:
- `python run.py report` is a placeholder; use `track report`.
- Open-tracking figures are approximate.

Details: [docs/IMPLEMENTATION_STATUS.md](docs/IMPLEMENTATION_STATUS.md).

---

## 🧱 Architecture

Polyspan is one product in one repository, with applications that are built and tested independently:

| Folder | What it is | Needs | Status |
|---|---|---|---|
| `run.py`, `main.py`, `services/`, `backend/`, `tests/` | The command-line tool and its tests | Python 3.13 | ✅ Working |
| `apps/web/` | The project website (Next.js, static export) | Node.js 20.9+ | ✅ Live (beta) |
| `docs/` | The authoritative documentation | - | - |

The Python tool never needs Node.js, and the website never needs Python. There is no desktop app folder yet.
Contributors work on the Python tool, its tests and its documentation; the website is maintained by the maintainers.

<details>
<summary>Run the website locally (maintainers)</summary>

```bash
cd apps/web
npm ci             # install the locked dependencies
npm run dev        # development server at http://localhost:3000
npm run check      # type check, lint and static build, as CI does
npm run preview    # serve the built site from out/
```

More: [apps/web/README.md](apps/web/README.md).

</details>

**Today: the command-line tool**

```mermaid
flowchart TB
    CLI["run.py / main.py<br/>commands"] --> SVC["services/<br/>outreach, templates, refresh, tracking"]
    SVC --> GAPI["Gmail API · Sheets API"]
    SVC --> DB[("SQLite<br/>data/tracking.db")]
    CLI --> BK["backend/infrastructure<br/>database migrations"]
    BK --> DB
```

**Proposed, not implemented: the desktop app**

```mermaid
flowchart LR
    UI["Desktop app<br/>(proposed)"] -. "messages over stdin/stdout" .-> PY["Python sidecar<br/>(proposed)"]
    PY -.-> SVC["the same Python code<br/>as the CLI"]
```

The desktop app would only display things and ask for actions. All rules, including the safety locks, would stay in
Python.

More detail:
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md): the current design;
- [docs/design/desktop-architecture.md](docs/design/desktop-architecture.md): the desktop proposal.

---

## 🤝 Contributing

New to open source? You are welcome here. **You do not need a Google account to contribute**: the tests use fake
Gmail and Sheets services.

```mermaid
flowchart LR
    A["1 Explore<br/>this README"] --> B["2 Set up<br/>Quick start"] --> C["3 Run tests<br/>pytest"] --> D["4 Pick a task"] --> E["5 Ask to be<br/>assigned"] --> F["6 Open a<br/>pull request"]
```

1. **Explore.** Read this page and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).
2. **Set up.** Follow the [Quick start](#-quick-start).
3. **Run the tests.** `python -m pytest` should pass before you change anything.
4. **Pick a task.**
   - Browse the open [GitHub issues](https://github.com/GEARdHAX/polyspan/issues), or start with the
     [good first issues](docs/contributors/GOOD_FIRST_ISSUES.md).
   - Or browse the [contributor task directory](docs/contributors/README.md), sorted by level.
5. **Discuss and get assigned.** Comment on the issue, or open one quoting the task, and wait to be assigned. That
   way two people don't do the same work.
6. **Open a pull request.** Fill in the template and describe how you tested it.

Read [CONTRIBUTING.md](CONTRIBUTING.md) before your first pull request, and follow our
[Code of Conduct](CODE_OF_CONDUCT.md).

Questions, or want project updates? Join the [Polyspan Discord](https://discord.gg/PrrUQPJTjy). Discord is for
discussion; issues, assignments and code review stay on GitHub.

---

## 🧭 Roadmap

Community-edition priorities, in order:

1. **Foundation:**
   - automatic tests on every pull request;
   - tests for the drafted application code;
   - a reproducible installation.
2. **Easier start:**
   - a troubleshooting guide;
   - a better `validate`;
   - a demo mode without a Google account;
   - simpler Google setup.
3. **Desktop app:** a basic desktop application, after the foundation is in place.

There are no dates: Polyspan is built by volunteers. Full roadmap: [docs/ROADMAP.md](docs/ROADMAP.md).

---

## 📚 Documentation

| Document | For |
|---|---|
| [Daily routine](docs/daily-routine.md) | Every command, and a safe everyday workflow |
| [Tracking setup](docs/tracking-setup.md) | Optional open and click tracking |
| [Scheduled refresh](docs/refresh-task.md) | Refreshing replies and bounces automatically on Windows |
| [Architecture](docs/ARCHITECTURE.md) | How the code fits together |
| [Implementation status](docs/IMPLEMENTATION_STATUS.md) | What is done, drafted and planned |
| [Troubleshooting](docs/TROUBLESHOOTING.md) | Common errors, their causes and safe fixes |
---

## 🔒 Security, privacy and licence

- **Found a vulnerability?** Please report it privately as described in [SECURITY.md](SECURITY.md), not in a public
  issue.
- **Privacy and terms:** [PRIVACY.md](PRIVACY.md) · [TERMS.md](TERMS.md). Polyspan runs on your own computer and has no
  server of its own. Your contacts stay in your Google account and on your computer.
- **Licence:** [MIT](LICENSE).

<div align="center">

<sub>Polyspan: you handle the conversations, Pounce handles the busywork.</sub>

</div>
