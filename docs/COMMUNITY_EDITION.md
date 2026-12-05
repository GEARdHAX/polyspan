# The community edition

Polyspan is open source under the [MIT licence](../LICENSE). Everything in this repository is the **community
edition**: free to use, study, change and share under that licence.

## What the community edition includes today

Only features that exist and are tested are listed here. Planned work is in the [roadmap](ROADMAP.md).

- The command-line tool (`run.py`): send personalised email from Google Sheet rows through your own Gmail account.
- Strict templates: a blank value skips the row, and a missing or unedited template stops a real send before it
  starts.
- **Safety, never optional:**
  - sending is off by default (`DRY_RUN`, `ENABLE_EMAIL_SENDING`);
  - a typed confirmation;
  - duplicate-send prevention;
  - *uncertain* sends are never retried silently;
  - an OS run lock;
  - a refresh before every send;
  - a last-moment re-check of each recipient.
- Reply and bounce detection from your Gmail, with `Merge status` written back to the sheet.
- The local SQLite history of every message and event, with versioned database upgrades.
- The `daily` routine, `resend`, `clear-bounced`, `track report`, and the scheduled refresh (Windows).
- Optional open and click tracking, off by default ([tracking-setup.md](tracking-setup.md)).
- The tests, the developer tooling and the documentation.

When the desktop application in the roadmap is built, a basic version of it belongs to the community edition too.

## Principles

1. **The community edition is useful on its own.** You can clone, install, configure and use it without paying,
   without an account with us, and without any service we run.
2. **Safety, privacy and reliability are never paid features.** This covers the safety switches, duplicate-send
   prevention, credential handling, data deletion and fixes for security problems.
3. **Nothing in the community edition will be taken away** to make a paid product more attractive. Code released
   under the MIT licence stays available under it.
4. **Your data stays yours.** The community edition runs on your computer, uses your own Google account and OAuth
   client, and sends nothing to the project.

## Possible future paid offerings

The maintainer may later offer optional paid capabilities or services alongside the community edition, to fund
development. Nothing like that exists today, and nothing is decided. If it happens:

- it will be clearly separate from this repository, and clearly labelled;
- it will not require changes that weaken the community edition;
- this page will say what is community and what is not.

## Contributions

Contributions to this repository are made under its MIT licence (see [CONTRIBUTING.md](../CONTRIBUTING.md)). If the
contribution terms ever change, for example by introducing a contributor agreement, it will be announced and will
apply only to new contributions.
