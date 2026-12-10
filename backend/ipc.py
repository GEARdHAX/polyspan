"""JSON-lines IPC service for Polyspan."""

from __future__ import annotations

import json
import os
import sys
from threading import Event, Lock, Thread

PROTOCOL_VERSION = 1
MAX_LINE_BYTES = 1024 * 1024


class IPCError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


def _response(request_id, *, result=None, error=None):
    response = {
        "protocol_version": PROTOCOL_VERSION,
        "request_id": request_id,
        "ok": error is None,
    }
    if error is not None:
        response["error"] = error
    else:
        response["result"] = result
    return response


def _handle_request(request, jobs=None):
    if not isinstance(request, dict):
        raise IPCError("invalid_request", "Request must be a JSON object.")

    if "method" not in request:
        raise IPCError("missing_method", "Request method is required.")

    method = request["method"]

    if not isinstance(method, str) or not method:
        raise IPCError("invalid_request", "Method must be a non-empty string.")

    if method == "hello":
        from backend.infrastructure.database.migrations import load_migrations

        migrations = load_migrations()
        return {
            "application_version": os.environ.get("POLYSPAN_VERSION", "unknown"),
            "schema_version": max((m.version for m in migrations), default=0),
        }

    if method == "ping":
        return {"pong": True}

    if method == "status":
        from services.paths import resolve
        from backend.infrastructure.database.migrations import status

        db_path = resolve(os.environ.get("TRACKING_DB_PATH") or "data/tracking.db")
        return {
            "database": status(db_path),
            "database_path": db_path,
        }

    if jobs is not None and method in ("jobs.start", "jobs.list", "jobs.get", "jobs.cancel"):
        from backend.application.errors import AppError

        try:
            return jobs.request(method, request.get("params", {}))
        except AppError as exc:
            raise IPCError(exc.code, exc.message) from exc

    raise IPCError("unknown_method", f"Unknown method: {method}")


def _process_line(raw_line, jobs=None):
    request_id = None

    try:
        line = raw_line.decode("utf-8")
    except UnicodeDecodeError:
        return _response(
            None,
            error={"code": "invalid_encoding", "message": "Request must use UTF-8 encoding."},
        )

    try:
        request = json.loads(line)
    except json.JSONDecodeError:
        return _response(
            None,
            error={"code": "invalid_json", "message": "Request contains invalid JSON."},
        )

    if isinstance(request, dict):
        request_id = request.get("request_id")

    try:
        result = _handle_request(request, jobs)
        return _response(request_id, result=result)
    except IPCError as exc:
        return _response(
            request_id,
            error={"code": exc.code, "message": exc.message},
        )
    except Exception:
        return _response(
            request_id,
            error={"code": "internal_error", "message": "Request could not be processed."},
        )


def _claim_protocol_stdout():
    """Preserve protocol stdout, then redirect ordinary output to stderr."""
    protocol_stdout = os.fdopen(
        os.dup(sys.stdout.fileno()),
        "w",
        encoding="utf-8",
        buffering=1,
    )
    os.dup2(sys.stderr.fileno(), sys.stdout.fileno())
    sys.stdout = sys.stderr
    return protocol_stdout


def main():
    from backend.jobs.manager import JobManager

    protocol_stdout = _claim_protocol_stdout()
    jobs = JobManager()
    stop = Event()
    output_lock = Lock()
    dispatch_lock = Lock()

    def write(message):
        with output_lock:
            if stop.is_set():
                return
            protocol_stdout.write(json.dumps(message, separators=(",", ":")) + "\n")
            protocol_stdout.flush()

    def watch_jobs():
        while not stop.wait(0.5):
            try:
                with dispatch_lock:
                    for event in jobs.events():
                        write({"protocol_version": PROTOCOL_VERSION, **event})
            except BrokenPipeError:
                return
            except Exception:
                print("Job progress could not be read.", file=sys.stderr)

    watcher = Thread(target=watch_jobs, daemon=True)
    watcher.start()
    try:
        while True:
            raw_line = sys.stdin.buffer.readline(MAX_LINE_BYTES + 1)

            if not raw_line:
                break

            if len(raw_line) > MAX_LINE_BYTES:
                response = _response(
                    None,
                    error={
                        "code": "line_too_long",
                        "message": "Request exceeds the 1 MiB limit.",
                    },
                )
                write(response)

                # Discard the remainder of this oversized line.
                while raw_line and not raw_line.endswith(b"\n"):
                    raw_line = sys.stdin.buffer.readline(MAX_LINE_BYTES + 1)
                continue

            if raw_line.endswith(b"\n"):
                raw_line = raw_line[:-1]
            if raw_line.endswith(b"\r"):
                raw_line = raw_line[:-1]

            if not raw_line:
                response = _response(
                    None,
                    error={"code": "empty_request", "message": "Request line is empty."},
                )
            else:
                with dispatch_lock:
                    write(_process_line(raw_line, jobs))
                continue

            write(response)
    finally:
        stop.set()
        with output_lock:
            protocol_stdout.close()


if __name__ == "__main__":
    main()

