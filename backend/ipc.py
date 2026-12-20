"""JSON-lines IPC service for Polyspan."""

from __future__ import annotations

import json
import math
import os
import sys
from threading import Event, Lock, Thread

from backend.ipc_contracts import METHODS, PROTOCOL_VERSION, public_error, schema, valid

# Keep file-derived settings out of the process overrides on subsequent refreshes.
_PROCESS_ENV = dict(os.environ)
MAX_LINE_BYTES = 1024 * 1024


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
    method = request["method"]

    if method == "hello":
        from backend.infrastructure.database.migrations import load_migrations

        migrations = load_migrations()
        return {
            "protocol_version": PROTOCOL_VERSION,
            "application_version": os.environ.get("POLYSPAN_VERSION") or "unknown",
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

    if method in ("app.status", "templates.list"):
        from backend.application import desktop
        from backend.application.context import AppContext

        ctx = AppContext.load(_PROCESS_ENV)
        return desktop.status(ctx) if method == "app.status" else desktop.templates(ctx, request["params"])

    if method == "templates.get":
        from contextlib import closing
        from backend.application.context import AppContext
        from backend.application.db import open_db
        from backend.application.templates import get_template

        ctx = AppContext.load(_PROCESS_ENV)
        with closing(open_db(ctx.db_path, write=False)) as conn:
            return get_template(conn, request["params"]["id"])

    if method == "schedule.status":
        from services.schedule_status import status

        return status()

    if method == "shutdown":
        if jobs is not None and request["params"].get("cancel_jobs", True):
            jobs.shutdown(cancel_jobs=True)
        return {}

    return jobs.request(method, request["params"])


def _parse_float(text):
    value = float(text)
    if not math.isfinite(value):
        raise ValueError("Number is not finite")
    return int(value) if value.is_integer() and abs(value) <= 2**53 - 1 else value


def _reject_constant(_text):
    raise ValueError("Non-JSON constant")


def _process_line(raw_line, jobs, *, ready):
    from backend.application.errors import AppError

    try:
        request = json.loads(raw_line.decode("utf-8"), parse_float=_parse_float, parse_constant=_reject_constant)
    except (ValueError, RecursionError):
        return _response(None, error=public_error("INVALID_REQUEST"))

    request_id = request.get("request_id") if isinstance(request, dict) else None
    if not isinstance(request_id, str) or not 1 <= len(request_id) <= 128:
        request_id = None

    if not valid(request, schema("protocol", "request")):
        return _response(request_id, error=public_error("INVALID_REQUEST"))
    method = request["method"]
    if jobs is None and method not in (
        "hello", "app.status", "templates.list", "templates.get", "schedule.status", "shutdown"
    ):
        return _response(request_id, error=public_error("UNKNOWN_METHOD"))
    if method not in METHODS:
        return _response(request_id, error=public_error("UNKNOWN_METHOD"))
    if not ready and method != "hello":
        return _response(request_id, error=public_error("INVALID_REQUEST"))
    if not valid(request["params"], schema(method, "params")):
        return _response(request_id, error=public_error("VALIDATION_FAILED"))

    try:
        result = _handle_request(request, jobs)
        if not valid(result, schema(method, "result")):
            return _response(request_id, error=public_error("INTERNAL"))
        return _response(request_id, result=result)
    except AppError as exc:
        return _response(request_id, error=public_error(exc.code))
    except TimeoutError:
        return _response(request_id, error=public_error("TIMEOUT"))
    except Exception:
        return _response(request_id, error=public_error("INTERNAL"))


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


def main(*, read_only=False):
    protocol_stdout = _claim_protocol_stdout()
    jobs = None
    if not read_only:
        from backend.jobs.manager import JobManager

        jobs = JobManager()
    ready = False
    stop = Event()
    output_lock = Lock()
    dispatch_lock = Lock()

    def write(message):
        with output_lock:
            if stop.is_set():
                return
            try:
                line = json.dumps(message, separators=(",", ":"), allow_nan=False)
            except (ValueError, TypeError, RecursionError):
                line = ""
            if not line or len(line.encode("utf-8")) > MAX_LINE_BYTES:
                if "event" in message:
                    # Retain terminal status and direct clients to jobs.get.
                    message = {**message, "data": {**message["data"], "result": None}}
                    line = json.dumps(message, separators=(",", ":"), allow_nan=False)
                    if len(line.encode("utf-8")) > MAX_LINE_BYTES:
                        return False
                else:
                    failure = _response(message["request_id"], error=public_error("INTERNAL"))
                    line = json.dumps(failure, separators=(",", ":"))
                    protocol_stdout.write(line + "\n")
                    protocol_stdout.flush()
                    return False
            protocol_stdout.write(line + "\n")
            protocol_stdout.flush()
            return True

    def watch_jobs():
        while not stop.wait(0.5):
            try:
                with dispatch_lock:
                    if ready:
                        for event in jobs.events():
                            message = {"protocol_version": PROTOCOL_VERSION, **event}
                            if valid(message, schema("job-events", "event")):
                                write(message)
            except BrokenPipeError:
                return
            except Exception:
                print("Job progress could not be read.", file=sys.stderr)

    if jobs is not None:
        Thread(target=watch_jobs, daemon=True).start()
    try:
        while raw_line := sys.stdin.buffer.readline(MAX_LINE_BYTES + 3):
            # Count payload bytes. A LF or CRLF terminator is outside the limit.
            payload = raw_line.removesuffix(b"\n").removesuffix(b"\r") if raw_line.endswith(b"\n") else raw_line
            if len(payload) > MAX_LINE_BYTES:
                write(_response(None, error=public_error("INVALID_REQUEST")))
                while raw_line and not raw_line.endswith(b"\n"):
                    raw_line = sys.stdin.buffer.readline(MAX_LINE_BYTES + 3)
                continue
            try:
                parsed = json.loads(payload.decode("utf-8"), parse_float=_parse_float, parse_constant=_reject_constant)
                requested_shutdown = isinstance(parsed, dict) and parsed.get("method") == "shutdown"
            except (ValueError, RecursionError):
                requested_shutdown = False
            with dispatch_lock:
                response = _process_line(payload, jobs, ready=ready)
                if write(response) and response["ok"] and "protocol_version" in response["result"]:
                    ready = True
                if requested_shutdown and response["ok"]:
                    stop.set()
            if stop.is_set():
                break
    finally:
        stop.set()
        with output_lock:
            protocol_stdout.close()


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["--read-only"]):
        raise SystemExit("Usage: python -m backend.ipc [--read-only]")
    main(read_only=bool(sys.argv[1:]))

