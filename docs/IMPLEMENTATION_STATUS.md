# Polyspan — implementation status

Last updated: 2026-12-01.

## Completed

- Tab-aware sending, tracking database, reply/bounce ingestion, status sync, refresh-before-send, daily routine,
  `resend`, `clear-bounced`, quick scan, scheduled-task scripts.
- Security and quality work: header-injection and address-validation regression tests, dry-run safety tests, test
  isolation from `.env`, a development configuration with sending and tracking off, sample-template guard.
- Open-source preparation: MIT licence, README, CONTRIBUTING (with a policy on AI-assisted contributions), Code of
  Conduct (Contributor Covenant 2.1), SECURITY policy, issue and pull-request templates, architecture / audit /
  roadmap documents, and 18 drafted starter issues in `docs/swoc/`.

## Existing capabilities

See [ROADMAP.md](ROADMAP.md#existing-capabilities-verified-in-code-and-tests).

## Known bugs and gaps

- `run.py report` prints a placeholder (issue 03).
- No CI, no type hints, no schema versioning, no dependency vulnerability scan.
- Open-tracking figures are approximate by nature.

## Security findings

See [SECURITY_AUDIT.md](SECURITY_AUDIT.md). Open: token stored as a plain file, recipient addresses in local logs,
sequential full scans can hit rate limits, no vulnerability scan, no CI.

## Test status

366 passed, 0 failed, 0 skipped. Coverage 83 % (measured). Ruff: 90 findings, none blocking.

## Pending (needs the maintainer)

- Choose how private vulnerability reports are received (see `SECURITY.md`) and add the contact method to
  `CODE_OF_CONDUCT.md`.
- Publish the starter issues and create their labels.
- Enable CI (issue 13) once the repository is published.

## Next recommended task

Issue 13 (CI), so every contribution is tested automatically, then issue 06 (log privacy).
