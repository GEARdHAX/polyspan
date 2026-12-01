# Introduce versioned SQLite migrations for the tracking database

**Difficulty:** Hard
**Labels:** `SWoC-Hard`, `enhancement`, `reliability`

## Problem / Context
`TrackingStore.init()` creates tables with `CREATE TABLE IF NOT EXISTS` and nothing records which schema version a database file has. Any future change (a new column, a new index) would either silently not apply to existing databases or require users to delete their data. The database holds the only record of what was sent, so it must never be lost.

## Expected behavior
A small migration system upgrades existing databases safely and records the version.

## Acceptance criteria
- [ ] A `schema_version` value is stored in the existing `meta` table; a database with no value is treated as version 1 (today's schema).
- [ ] Migrations are an ordered list of named steps; each runs inside a transaction and is skipped if already applied; running twice changes nothing.
- [ ] Before the first migration the database file is copied next to it (for example `tracking.db.bak-<version>`); if the copy fails, the migration does not run.
- [ ] A migration that fails rolls back and leaves the database exactly as it was, with a clear error.
- [ ] Data is never deleted by a migration. Opening a database NEWER than the code understands is refused with a clear message.
- [ ] A first real migration adds an index that matches an existing query (for example `messages(state, tab)`, which `message_rows` filters on; `messages(recipient)` and `events(message_id, type)` already exist) to prove the mechanism.

## Suggested modules
- `services/tracking_store.py` (`SCHEMA`, `init`, `meta_get`, `meta_set`)
- `tests/test_tracking_core.py`
- `docs/ARCHITECTURE.md`

## Implementation notes
- Keep it dependency-free (plain `sqlite3`).
- Study `_tx()` for how transactions are used today.
- Think about two processes opening the database at the same time; the run lock does not cover `track serve`.

## Testing requirements
- Create a database with the CURRENT schema (a fixture), fill it with sample rows, migrate, and assert every row is unchanged.
- Tests for: idempotency, failure rollback, backup created, newer-version refusal, and a fresh database reaching the latest version.

---
Before you start: comment on the issue and wait to be assigned. Read [CONTRIBUTING.md](../../../CONTRIBUTING.md),
including the policy on AI-assisted contributions. You are responsible for every line you submit.
