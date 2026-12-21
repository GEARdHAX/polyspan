import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def run_ipc(tmp_path, payload):
    env = os.environ.copy()
    env["POLYSPAN_HOME"] = str(tmp_path)
    env["TRACKING_DB_PATH"] = "data/tracking.db"
    return subprocess.run(
        [sys.executable, "-m", "backend.ipc"], input=payload, capture_output=True,
        cwd=ROOT, env=env, timeout=15,
    )


def request(method, **overrides):
    value = {"protocol_version": 1, "request_id": method, "method": method, "params": {}, **overrides}
    return json.dumps(value).encode() + b"\n"


def responses(stdout):
    return [json.loads(line) for line in stdout.decode("utf-8").splitlines()]


def test_hello_ping_and_status_are_json_lines(tmp_path):
    process = run_ipc(tmp_path, request("hello") + request("ping") + request("status"))
    assert process.returncode == 0
    assert process.stderr == b""
    hello, ping, status = output = responses(process.stdout)
    assert [item["request_id"] for item in output] == ["hello", "ping", "status"]
    assert all(item["ok"] and item["protocol_version"] == 1 for item in output)
    assert hello["result"]["protocol_version"] == 1
    assert hello["result"]["schema_version"] == 3
    assert hello["result"]["application_version"]
    assert ping["result"] == {"pong": True}
    assert status["result"]["database"]["exists"] is False
    assert not (tmp_path / "data" / "tracking.db").exists()


def test_bad_version_is_refused_before_any_handler_dispatch(tmp_path):
    data = request("hello", protocol_version=2) + request("ping") + request("hello") + request("ping")
    process = run_ipc(tmp_path, data)
    mismatch, premature, hello, ping = responses(process.stdout)
    assert mismatch["error"]["code"] == premature["error"]["code"] == "INVALID_REQUEST"
    assert hello["ok"] and ping["ok"]


def test_malformed_and_unknown_requests_return_sanitized_errors(tmp_path):
    secret = "private@example.test"
    payload = (
        b"not-json\n[]\n\n\xff\n" + request("hello") + request(secret, request_id="unknown")
        + request("jobs.list", params={"limit": 101}) + request("ping", params={"bad": secret})
        + request("ping")
    )
    result = run_ipc(tmp_path, payload)
    assert result.returncode == 0
    output = responses(result.stdout)
    assert [item["error"]["code"] for item in output[:4]] == ["INVALID_REQUEST"] * 4
    assert output[5]["error"]["code"] == "UNKNOWN_METHOD"
    assert [item["error"]["code"] for item in output[6:8]] == ["VALIDATION_FAILED"] * 2
    assert output[-1]["ok"]
    assert secret.encode() not in result.stdout


def test_oversized_line_is_discarded_and_service_continues(tmp_path):
    limit = 1024 * 1024
    ping = request("ping").rstrip(b"\n")
    boundary = ping.ljust(limit, b" ")
    oversized = ping.ljust(limit + 4096, b" ")
    process = run_ipc(tmp_path, request("hello") + boundary + b"\r\n" + oversized + b"\n" + request("ping"))
    assert process.returncode == 0
    hello, exact, rejected, after = responses(process.stdout)
    assert hello["ok"] and exact["ok"] and after["ok"]
    assert rejected["error"]["code"] == "INVALID_REQUEST"
    assert rejected["request_id"] is None


def test_shutdown_replies_then_exits_without_processing_more_requests(tmp_path):
    process = run_ipc(tmp_path, request("hello") + request("shutdown") + request("ping"))
    assert process.returncode == 0
    output = responses(process.stdout)
    assert len(output) == 2
    hello, shutdown = output
    assert hello["ok"]
    assert shutdown["ok"] and shutdown["result"] == {}


def test_legacy_print_cannot_corrupt_protocol_stdout(tmp_path):
    script = """
import io
import sys
import backend.ipc as ipc

sys.stdin = type('Input', (), {'buffer': io.BytesIO(sys.argv[1].encode())})()
original = ipc._handle_request

def noisy_handler(request, jobs=None):
    print("legacy diagnostic")
    return original(request, jobs)

ipc._handle_request = noisy_handler
ipc.main()
"""
    result = subprocess.run(
        [sys.executable, "-c", script, (request("hello") + request("ping")).decode()],
        capture_output=True, cwd=ROOT, env={**os.environ, "POLYSPAN_HOME": str(tmp_path)}, timeout=15,
    )
    assert result.returncode == 0
    hello, ping = responses(result.stdout)
    assert hello["ok"]
    assert ping["result"] == {"pong": True}
    assert b"legacy diagnostic" in result.stderr
