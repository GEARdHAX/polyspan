# Contributor readiness

Status on 2026-12-04. This page says which tasks can be assigned, which are blocked, and in what order to take them.
Task details: [README.md](README.md) (tasks 01-18) and [application-tasks.md](application-tasks.md) (H1-H13).

## 1. What blocks every task today

The repository is not yet public. Until the maintainer has done the steps below, **no task can be assigned**:
- published the repository;
- created the labels listed in [README.md](README.md#labels-to-create-when-publishing);
- published the tasks as issues;
- set a contact in `CODE_OF_CONDUCT.md` and `SECURITY.md`.

After that, the status below applies.

## 2. Ready to assign after publication

All of these have complete specifications, need no Google account (the tests use fakes), and do not depend on another
open task.

| Level | Tasks |
|---|---|
| Beginner | 01, 02, 03, 04, 05, 06, H1, H12 |
| Beginner/Intermediate | H2 |
| Intermediate | 07, 08, 09, 10, 11, 12, 13\*, H3, H4, H6, H8 |
| Experienced | 14, 15, 17, 18 |

\* Task 13 (CI) needs the public repository, because GitHub Actions runs there. It should be the first task merged:
every later pull request is then tested automatically.

## 3. Blocked by another task

| Task | Waits for | Why |
|---|---|---|
| 16 (split `main.py`) | H1, and ideally the `main.py` tasks in flight | Both edit `main.py`. A refactor in parallel with feature work there causes painful conflicts. |
| H5 (runner end-to-end tests) | H4 | Needs demo homes. |
| H7 (job manager) | H2-H6 | Builds on draft code that has no tests yet. |
| H9 (sidecar) | 18, H7, H8 | Extends 18; uses jobs and schemas. |
| H10 (Electron, read-only) | H9 | Needs the sidecar. |
| H11 (Electron, write screens) | H10, H5 | Needs the shell and proven send safety. |
| H13 (desktop docs) | H4; H10 for screenshots | Screenshots only from a demo home. |
| 17 and H12 | each other | Both change `scripts/*.ps1`. Assign one at a time (H12 first, it is smaller). |

## 4. Conflicts to manage when assigning

- **`main.py`** is edited by 03, 05, 07, 08, 09, 11, 12, 16 and H1. Assign at most two of these at the same time, and
  keep 16 until the others have landed.
- **`services/outreach_service.py`** (the sending engine) is touched by 10, and read by H3 and H5. Changes there need
  the maintainer's review.
- **`scripts/*.ps1`**: 17 and H12 (see above).

## 5. Recommended order

1. **13** (CI), so every contribution is tested on Linux and Windows.
2. **H1** (Ruff on new code), then the beginner tasks in any order: 01-06, H12.
3. **H2, H3, H4, H6** in parallel (tests for the draft application).
4. **H5**, which is the most safety-critical. Do not build on `runner.py` before it is merged.
5. **H7, H8, 18**, then **H9**, then **H10**, then **H11**, then **H13**.
6. Intermediate and experienced command-line tasks (07-12, 14, 15, 17) can run alongside, subject to section 4.
   Keep **16** for last.

## 6. Suggestions by experience

- **First contribution:** 01 (documentation), 02 (tests), 04 (lint clean-up), H1.
- **Some Python experience:** 03, 05, H2, H12.
- **Comfortable with tests and SQLite:** 07, 11, H3, H6.
- **Experienced:** H5 (send safety), 15 (Gmail batching), 18 (JSON Lines), H7 (processes).

## 7. Checked on 2026-12-04

- A clean copy of the publishable files installs with `pip install -r requirements-dev.txt` on Python 3.13.5. Its
  test run gave 498 passed and 1 skipped; the skip is a test that needs a `.git` folder.
- One test was failing only inside a Windows virtual environment. It was fixed in the test, not the product:
  `tests/test_refresh_and_send.py` now starts the base interpreter.
- `python run.py --help`, `db status`, `db migrate` (preview) and `validate` work without Google credentials.
- Commands that need Google (`tabs`, `preview`, `daily`, sign-in) were not checked. Contributors do not need them for
  the tasks above.
