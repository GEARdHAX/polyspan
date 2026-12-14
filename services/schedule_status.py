"""Read-only health of the two Windows scheduled tasks (issue #23).

The only Task Scheduler call is a read-only `schtasks /query`: this module creates, changes,
runs and deletes nothing. The child process starts hidden, gets an argument list (never a
shell command string), and its output is parsed defensively: a missing task, an unexpected
format, a missing `schtasks` or a non-Windows machine become a plain state, never an
exception. Task definitions are not returned, so no account name or path leaves Python.
"""

from __future__ import annotations

import subprocess
import sys

# The names the install scripts use by default (scripts/install_refresh_task.ps1,
# scripts/install_tracker_task.ps1). The tasks stay registered when the app is closed.
REFRESH_TASK = "Polyspan-Refresh"
TRACKER_TASK = "Polyspan-Tracker"
TASKS = (("refresh", REFRESH_TASK), ("tracker", TRACKER_TASK))

TIMEOUT_SECONDS = 10.0
_CREATE_NO_WINDOW = 0x08000000
_NOT_RUN = {"", "n/a", "never", "unknown"}
_MAX_RESULT = 2**32 - 1
_LAST_RUN_MAX = 64


def _query_arguments(name: str) -> list[str]:
    """A read-only query for one task. Every other `schtasks` option stays unused."""
    return ["schtasks", "/query", "/tn", name, "/fo", "LIST", "/v"]


def _parse_fields(stdout: str) -> dict[str, str]:
    """The `Label: value` lines this module needs, keyed by the normalized label."""
    fields = {}
    for line in stdout.splitlines():
        label, separator, value = line.partition(":")
        if not separator:
            continue
        fields.setdefault(" ".join(label.split()).lower(), value.strip())
    return fields


def _last_run(value: str | None) -> str | None:
    text = (value or "").strip()
    if text.lower() in _NOT_RUN:
        return None
    return text[:_LAST_RUN_MAX]


def _last_result(value: str | None) -> int | None:
    text = (value or "").strip()
    if not text:
        return None
    try:
        result = int(text, 16) if text.lower().startswith("0x") else int(text)
    except ValueError:
        return None
    return result if 0 <= result <= _MAX_RESULT else None


def _task(task_id: str, name: str, *, found: bool, stdout: str = "") -> dict:
    if not found:
        return {"id": task_id, "name": name, "found": False, "last_run": None, "last_result": None}
    fields = _parse_fields(stdout)
    return {
        "id": task_id,
        "name": name,
        "found": True,
        "last_run": _last_run(fields.get("last run time")),
        "last_result": _last_result(fields.get("last result")),
    }


def _unavailable(reason: str) -> dict:
    return {
        "available": False,
        "reason": reason,
        "tasks": [_task(task_id, name, found=False) for task_id, name in TASKS],
    }


def status(*, platform: str | None = None, runner=None) -> dict:
    """Read both scheduled tasks. `platform` and `runner` exist so tests need no real task."""
    platform = sys.platform if platform is None else platform
    if platform != "win32":
        return _unavailable("not_windows")
    runner = runner or subprocess.run

    tasks = []
    missing_command = False
    for task_id, name in TASKS:
        try:
            completed = runner(
                _query_arguments(name),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=TIMEOUT_SECONDS,
                shell=False,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", _CREATE_NO_WINDOW),
            )
        except FileNotFoundError:
            missing_command = True
            tasks.append(_task(task_id, name, found=False))
            continue
        except (OSError, subprocess.SubprocessError):
            # A timeout or a refused process is reported as "not found", not raised.
            tasks.append(_task(task_id, name, found=False))
            continue
        if completed.returncode != 0:
            tasks.append(_task(task_id, name, found=False))
            continue
        tasks.append(_task(task_id, name, found=True, stdout=completed.stdout or ""))

    if missing_command:
        return {"available": False, "reason": "schtasks_missing", "tasks": tasks}
    return {"available": True, "reason": None, "tasks": tasks}
