# Use Gmail batch requests for the full reply and bounce scan

**Difficulty:** Hard
**Labels:** `difficulty: hard`, `performance`

## Prerequisites
Gmail API batch requests, retry with backoff, `services/event_ingest.py`. Discuss the design first.

## Problem
`event_ingest.scan_threads` fetches one Gmail thread per sent message, one after another (`GmailService.get_thread_messages`). With about 870 messages a full scan took roughly 450-530 seconds in real use, and many calls in a short time can trigger `403 rateLimitExceeded`, which makes the refresh fail closed. `find_bounces` also fetches each notice message separately.

## Context
Performance of the full reply/bounce scan. Independent. Touches the fail-closed refresh path, so it gets extra review.

## Expected outcome
Thread and notice lookups are sent in batches, making a full scan several times faster while keeping the fail-closed behaviour.

## Scope
- **In scope:** Batched thread and notice lookups with per-item retry, equivalence tests, a measurement.
- **Out of scope:** Changing what is stored or written to the sheet.

## Acceptance criteria
- [ ] Use the Google client's `BatchHttpRequest` (or an equivalent) to fetch up to a fixed batch size per HTTP request; the size is a constant that is easy to change.
- [ ] Per-item errors are handled individually: a rate-limit error is retried with exponential backoff and jitter; an item that still fails is counted in `thread_error` exactly as today, so the refresh still refuses to send (`RefreshError`).
- [ ] Results are identical to the sequential implementation for the same inputs (prove it with a test that runs both on the same fake data).
- [ ] Document a measurement before and after, with the method used (even a simulated-latency benchmark with a fake service is acceptable).
- [ ] No change to what is stored in the database or written to the sheet.

## Relevant modules
- `services/gmail_service.py`
- `services/event_ingest.py` (`scan_threads`, `_thread_info`, `scan_notices`)
- `services/refresh.py`
- `tests/test_ingest_classification.py`
- `tests/test_quick_scan.py`

## Implementation notes
- Read the quick-scan code first (`inbound_thread_ids`): it already avoids most fetches, so this issue targets the daily full scan and the notice scan.
- Batching changes error semantics (one failing item must not abort the batch); design this before coding.

## Testing requirements
- A fake service that returns per-item successes and failures, including a rate-limit error that succeeds on retry.
- A regression test that `thread_error` is still counted and still stops a send.

---
Before you start: comment on the issue and wait to be assigned. Read [CONTRIBUTING.md](../../../CONTRIBUTING.md),
including the policy on AI-assisted contributions. You are responsible for every line you submit.
