# Store the Google sign-in token in the operating system keychain

**Difficulty:** Hard
**Labels:** `difficulty: hard`, `security`, `enhancement`

## Prerequisites
OAuth 2.0 tokens, the `keyring` library, `services/gmail_service.py`. Security-sensitive: discuss the design in the issue first.

## Problem
`GmailService` saves the Google sign-in as a plain file, `token.json`. It holds a long-lived refresh token whose scopes include `gmail.send`, `gmail.readonly` and `spreadsheets`, so any program or person who can read the user's files can send email as them. The file is git-ignored, but nothing protects it on disk (this is finding SEC-01 in `docs/SECURITY_AUDIT.md`).

## Context
Security hardening. Not required for the MVP: the token file lives in the Polyspan home folder (`POLYSPAN_HOME`), which the scheduled refresh can read. See [CONTRIBUTOR_HANDOFF.md](../../CONTRIBUTOR_HANDOFF.md).

## Expected outcome
An opt-in setting keeps the token in Windows Credential Manager, macOS Keychain or the Linux Secret Service instead of a file, with a safe way to move an existing token across.

## Scope
- **In scope:** Opt-in keychain storage behind `TOKEN_STORAGE`, a move command, tests with a fake backend.
- **Out of scope:** Changing the default (`file`) or the OAuth flow.

## Acceptance criteria
- [ ] New setting `TOKEN_STORAGE` with values `file` (default, today's behaviour, unchanged) and `keyring`.
- [ ] With `keyring`, `GmailService` reads and refreshes the token from the OS keychain and never writes `token.json`. Scheduled, non-interactive jobs (`interactive=False`) can read it; a locked or missing keychain raises the existing `AuthRequired` error with a clear message.
- [ ] A command (for example `run.py auth move-token`) copies an existing `token.json` into the keychain, verifies it can be read back, and only then offers to delete the file; it never deletes without confirmation.
- [ ] If no keychain backend is available, Polyspan says so and keeps working in `file` mode; it never silently falls back after the user chose `keyring`.
- [ ] The token value never appears in logs, exceptions or test output.
- [ ] The new dependency is pinned in `requirements.txt` and justified in the PR.

## Relevant modules
- `services/gmail_service.py` (token loading and saving)
- `config.py`
- `requirements.txt`
- `docs/SECURITY_AUDIT.md` (SEC-01)
- `README.md`

## Implementation notes
- The `keyring` library has an in-memory test backend (`keyring.backends.null` / a small fake class); use it so tests never touch a real keychain.
- Look at how `GmailService.__init__` handles scope changes and refresh; the same logic must work for both storage types.
- Keep the storage behind a tiny interface (`load()` / `save()`) so other storage types can be added later.

## Testing requirements
- Tests with a fake keyring backend: save, load, refresh and save again, missing entry, locked keychain, and the file-to-keychain move including the refusal to delete without confirmation.
- A test asserting the token string does not appear in captured logs or exception messages.

---
Before you start: comment on the issue and wait to be assigned. Read [CONTRIBUTING.md](../../../CONTRIBUTING.md),
including the policy on AI-assisted contributions. You are responsible for every line you submit.
