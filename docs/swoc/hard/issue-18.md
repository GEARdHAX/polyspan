# Add a read-only JSON-lines status service (groundwork for a desktop interface)

**Difficulty:** Hard
**Labels:** `SWoC-Hard`, `enhancement`, `architecture`

## Problem / Context
The only interface is a command line that prints text for humans. A future desktop or web interface needs a stable, machine-readable way to ask the Python code for status without parsing terminal output, and without any chance of it sending email.

## Expected behavior
`python run.py serve-stdio` reads one JSON request per line from standard input and answers with one JSON line on standard output.

## Acceptance criteria
- [ ] Requests have an `id` and a `method`; the response repeats the `id` and has either `result` or `error`. Supported read-only methods: `ping`, `status` (counts from the tracking database) and `report` (same data as `track report`).
- [ ] All logging goes to stderr or a log file, never to standard output.
- [ ] Malformed JSON, an unknown method, a missing field or an oversized line returns an `error` response; the service keeps running.
- [ ] Each request has a time limit; a long method cannot block the next request forever.
- [ ] The service never writes to the database or the sheet, never builds a Gmail service, and has no method that can send. A test enforces this by asserting that `build_outreach` is never called.
- [ ] The message format is documented in `docs/` with examples.

## Suggested modules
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
