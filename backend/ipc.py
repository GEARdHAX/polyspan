"""Read-only JSON-lines sidecar for the Electron main process.

The desktop shell talks to this process over stdin/stdout, one UTF-8 JSON object
per line. It answers `hello`, `ping` and `status` and nothing else: no email is
sent, no Google API is called, no row is written.

Run it during development with::

    python -m backend.ipc

Two properties matter more than the protocol itself:

* **stdout carries protocol frames only.** Anything the legacy `services/`
  package prints would corrupt the stream, so the real stdout file descriptor is
  duplicated for protocol output and fd 1 is pointed at stderr before the rest
  of the project is imported. A stray `print()` therefore lands in the log, not
  in the middle of a frame.
* **The database is opened read-only.** A status query must never create a file,
  migrate a schema or take a write lock.
"""

from __future__ import annotations

import json
import os
import sqlite3
import sys
from typing import IO, Any, Callable, Optional

PROTOCOL_VERSION = "1.0"
MAX_LINE_BYTES = 1024 * 1024  # 1 MiB, per the sidecar contract.

# Method names are fixed on purpose: an unknown method is an error, not a 404.
METHODS = ("hello", "ping", "status")

# ---------------- stdout discipline ----------------
# This block runs before any project import so that a module-level print() in
# services/ or main.py cannot reach the protocol stream. ``_PROTOCOL_FD`` keeps
# the original stdout; everything else is redirected to stderr.
_PROTOCOL_FD: Optional[int] = None


def _claim_stdout() -> int:
    """Duplicate the real stdout for protocol frames and point fd 1 at stderr."""
    global _PROTOCOL_FD
    if _PROTOCOL_FD is not None:
        return _PROTOCOL_FD
    _PROTOCOL_FD = os.dup(1)
    os.dup2(2, 1)
    # Replace the Python-level wrappers too; buffering the old object would keep
    # writing to the duplicated descriptor in the wrong order.
    sys.stdout = sys.stderr
    return _PROTOCOL_FD


def _protocol_writer() -> IO[str]:
    fd = _claim_stdout()
    return os.fdopen(fd, "w", encoding="utf-8", newline="\n", closefd=False)


def _connect(path: str, *, timeout: float, read_only: bool):
    """Import the database layer lazily.

    The redirect in `_claim_stdout()` has to be in place before this module is
    imported, so the import cannot sit at the top of the file: importing
    `backend.ipc` for a test must not steal the test process's stdout. Importing
    here means the first status query happens after the redirect, which is the
    order the contract asks for.
    """
    from backend.infrastructure.database.connection import connect

    return connect(path, timeout=timeout, read_only=read_only)


def app_version() -> str:
    """Application version as reported to the shell.

    There is no packaged version to read (the project runs as scripts), so the
    environment carries it when a build knows it and the fallback says so.
    """
    return os.getenv("POLYSPAN_VERSION", "0.0.0+unknown")


def database_path() -> str:
    """Database location, resolved the same way the rest of the project resolves it."""
    configured = os.getenv("TRACKING_DB_PATH") or os.path.join("data", "tracking.db")
    if os.path.isabs(configured):
        return configured
    home = os.getenv("POLYSPAN_HOME") or os.path.expanduser("~")
    return os.path.join(home, configured)


def read_schema_version(conn: sqlite3.Connection) -> Optional[int]:
    """Highest applied migration, or None when the database has no migration table."""
    try:
        row = conn.execute("SELECT MAX(version) FROM schema_migrations").fetchone()
    except sqlite3.DatabaseError:
        return None
    if row is None or row[0] is None:
        return None
    return int(row[0])


def _status() -> dict:
    """Read-only snapshot. Never creates the file, never migrates."""
    path = database_path()
    payload: dict[str, Any] = {
        "databasePath": path,
        "exists": os.path.exists(path),
        "schemaVersion": None,
        "readable": False,
        "tables": 0,
    }
    if not payload["exists"]:
        # Opening a missing path in read-write mode would create it; refusing here
        # keeps a status probe from having side effects.
        return payload

    conn = None
    try:
        conn = _connect(path, timeout=2.0, read_only=True)
        payload["schemaVersion"] = read_schema_version(conn)
        row = conn.execute(
            "SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'"
        ).fetchone()
        payload["tables"] = int(row[0]) if row else 0
        payload["readable"] = True
    except sqlite3.Error as exc:
        # A locked or corrupt file is reported, not raised: the shell stays usable.
        payload["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        if conn is not None:
            conn.close()
    return payload


def _error(code: str, message: str, request_id: Any = None) -> dict:
    return {
        "protocol": PROTOCOL_VERSION,
        "id": request_id,
        "ok": False,
        "error": {"code": code, "message": message},
    }


def _ok(result: dict, request_id: Any) -> dict:
    return {"protocol": PROTOCOL_VERSION, "id": request_id, "ok": True, "result": result}


def _dispatch(method: str) -> dict:
    if method == "hello":
        status = _status()
        return {
            "protocolVersion": PROTOCOL_VERSION,
            "appVersion": app_version(),
            "schemaVersion": status["schemaVersion"],
            "methods": list(METHODS),
            "readOnly": True,
        }
    if method == "ping":
        return {"pong": True}
    if method == "status":
        return _status()
    raise KeyError(method)


def handle_line(raw: bytes) -> dict:
    """Turn one input line into exactly one response frame."""
    if len(raw) > MAX_LINE_BYTES:
        return _error("line_too_long", f"Input exceeds {MAX_LINE_BYTES} bytes.")

    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return _error("invalid_encoding", "Input is not valid UTF-8.")

    text = text.strip()
    if not text:
        return _error("empty_request", "Input line is empty.")

    try:
        request = json.loads(text)
    except json.JSONDecodeError as exc:
        return _error("invalid_json", f"Input is not valid JSON: {exc.msg}.")

    if not isinstance(request, dict):
        return _error("invalid_request", "Request must be a JSON object.")

    request_id = request.get("id")
    method = request.get("method")
    if not isinstance(method, str) or not method:
        return _error("missing_method", "Request must carry a string 'method'.", request_id)
    if method not in METHODS:
        return _error(
            "unknown_method",
            f"Unknown method '{method}'. Supported: {', '.join(METHODS)}.",
            request_id,
        )

    try:
        return _ok(_dispatch(method), request_id)
    except Exception as exc:  # A handler fault must not kill the sidecar.
        return _error("internal_error", f"{type(exc).__name__}: {exc}", request_id)


def serve(stream: IO[bytes], write: Callable[[str], None]) -> int:
    """Process frames until EOF. Returns the process exit code."""
    for raw in iter(stream.readline, b""):
        # readline can return a partial line longer than the limit without a
        # trailing newline; handle_line reports it as line_too_long.
        write(json.dumps(handle_line(raw)) + "\n")
    return 0


def main() -> int:
    writer = _protocol_writer()
    try:
        return serve(sys.stdin.buffer, lambda frame: (writer.write(frame), writer.flush()))
    finally:
        writer.close()


if __name__ == "__main__":
    raise SystemExit(main())
