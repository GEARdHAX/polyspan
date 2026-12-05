# Add a read-only JSON-lines status service (groundwork for a desktop interface)

**Difficulty:** Hard
**Labels:** `difficulty: hard`, `enhancement`, `architecture`

## Prerequisites
Subprocesses, stdin/stdout, JSON, timeouts; read `docs/design/desktop-architecture.md` sections 3.3 and 4.

## Problem
The only interface is a command line that prints text for humans. A future desktop or web interface needs a stable, machine-readable way to ask the Python code for status without parsing terminal output, and without any chance of it sending email.

## Context
First, read-only step of the desktop connection (roadmap Phase 3). Tasks H8 (message schemas) and H9 (full sidecar) in [CONTRIBUTOR_HANDOFF.md](../../CONTRIBUTOR_HANDOFF.md) build on it. Use the message format in [docs/design/desktop-architecture.md](../../design/desktop-architecture.md) section 4 (`v`, `id`, `method`, `params`) so the work does not have to be redone.

## Expected outcome
`python run.py serve-stdio` reads one JSON request per line from standard input and answers with one JSON line on standard output.

## Scope
- **In scope:** A read-only `serve-stdio` mode with `ping`, `status` and `report`, documented messages, tests.
- **Out of scope:** Any method that writes, sends or contacts Google; the desktop app.

## Acceptance criteria
- [ ] Requests have an `id` and a `method`; the response repeats the `id` and has either `result` or `error`. Supported read-only methods: `ping`, `status` (counts from the tracking database) and `report` (same data as `track report`).
- [ ] All logging goes to stderr or a log file, never to standard output.
- [ ] Malformed JSON, an unknown method, a missing field or an oversized line returns an `error` response; the service keeps running.
- [ ] Each request has a time limit; a long method cannot block the next request forever.
- [ ] The service never writes to the database or the sheet, never builds a Gmail service, and has no method that can send. A test enforces this by asserting that `build_outreach` is never called.
- [ ] The message format is documented in `docs/` with examples.

## Relevant modules
- `main.py` (new mode)
- `services/reports.py`
- `services/tracking_store.py`
- new module e.g. `services/stdio_service.py`
- `docs/ARCHITECTURE.md`

## Implementation notes
- Validate messages against a small explicit schema; do not use `eval`.
- Keep the transport separate from the handlers so they can be unit-tested without pipes.
- Opening the SQLite database read-only (`mode=ro`) is a good extra safety net.

## Testing requirements
- Handler tests for each method and each error case.
- An end-to-end test that starts the mode as a subprocess, sends several lines and checks the replies, including a malformed line in the middle.

---
Before you start: comment on the issue and wait to be assigned. Read [CONTRIBUTING.md](../../../CONTRIBUTING.md),
including the policy on AI-assisted contributions. You are responsible for every line you submit.
