# Polyspan roadmap

Only features confirmed in the code are listed as existing. Everything else is a proposal; proposals marked with an
issue number are drafted in [docs/swoc/](swoc/README.md).

## Existing capabilities (verified in code and tests)

- Sheet-driven sending through Gmail with strict `{{placeholder}}` templates and an optional PDF attachment.
- Safety locks (`DRY_RUN`, `ENABLE_EMAIL_SENDING`), sample-template guard, per-run send limit.
- Duplicate-send protection: SQLite reservation, `uncertain` outcomes never retried, OS run lock, per-recipient
  re-check against the live sheet, suppression across tabs.
- Reply, out-of-office, automated-mail and bounce classification from Gmail; status written back to the sheet with
  a never-go-backwards policy and colour rules.
- Quick and full refresh scans, refresh-before-send (fails closed), Windows scheduled refresh.
- Optional open and click tracking (off by default) with a small local server.
- Commands: `daily`, `send`, `preview`, `resend`, `clear-bounced`, `refresh`, `track …`.

## Short-term (security, reliability, testing, developer experience)

| Item | Priority | Value | Depends on | Complexity | Modules | Acceptance (summary) | Issue |
|---|---|---|---|---|---|---|---|
| Central troubleshooting guide | Medium | Faster onboarding | - | Low | `docs/` | every message quoted exists in code | 01 |
| Sheets helper tests | Medium | Safer writes | - | Low | `google_sheets_service.py` | helpers pinned by tests | 02 |
| Real `report` command | Low | Removes a placeholder | - | Low | `main.py`, `reports.py` | totals from the database | 03 |
| Ruff clean-up | Low | Cleaner reviews | - | Low | `services/`, `tests/` | non-line-length findings gone | 04 |
| Stronger `validate` | Medium | Catch mistakes early | - | Low | `main.py` | templates, mapping, tracking checked | 05 |
| Log rotation and masked addresses | High | Privacy | - | Low | `logger.py` | rotating log, no full addresses | 06 |
| CI on Linux and Windows | High | Protects every PR | - | Medium | `.github/workflows/` | green matrix | 13 |
| Vulnerability scan of dependencies | High | Security | CI | Low | CI | scan runs in CI (not yet configured) | - |

## Medium-term (campaign management, analytics, scheduling, synchronisation)

| Item | Priority | Value | Depends on | Complexity | Modules | Issue |
|---|---|---|---|---|---|---|
| CSV export of reports | Medium | Sharing results | - | Medium | `reports.py` | 07 |
| Offline template preview | Medium | Work without credentials | - | Medium | `main.py`, templates | 08 |
| CSV import with validation and dedupe | High | Prevents bad data | - | Medium | `google_sheets_service.py` | 09 |
| Local do-not-contact list | High | Compliance | - | Medium | `outreach_service.py` | 10 |
| Follow-up candidates report | Medium | Saves manual work | - | Medium | `tracking_store.py` | 11 |
| Sending window | Medium | Better delivery timing | - | Medium | `config.py`, `main.py` | 12 |
| Type hints across `services/` | Medium | Maintainability | - | Medium | `services/` | - |

## Long-term (extensibility and a desktop application)

| Item | Priority | Value | Depends on | Complexity | Issue |
|---|---|---|---|---|---|
| Versioned database migrations | High | Safe upgrades; required before any schema change | - | High | 14 |
| Batched Gmail requests | Medium | Faster full scans, fewer rate limits | - | High | 15 |
| Split `main.py` into commands | Medium | Easier contribution | tests | High | 16 |
| Multiple Gmail accounts (profiles) | Medium | Several senders | 16 helps | High | 17 |
| JSON-lines status service | Medium | Groundwork for a desktop interface | 14 | High | 18 |
| Desktop application (Electron + React) around the Python backend | Low for now | Friendlier interface | 14, 16, 18 | Very high | - |
| Packaging and update strategy for Windows | Low for now | Easier install | desktop app | High | - |

The desktop application is **not started**. It depends on a stable backend interface (issue 18), migrations
(issue 14) and secure credential storage; it would be designed and reviewed before any code is written. Open-tracking
numbers will always be shown as approximate.
