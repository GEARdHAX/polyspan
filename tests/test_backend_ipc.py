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
        [sys.executable, "-m", "backend.ipc"],
        input=payload,
        capture_output=True,
        cwd=ROOT,
        env=env,
        timeout=15,
    )


def responses(stdout):
    return [json.loads(line) for line in stdout.decode("utf-8").splitlines()]


def test_hello_ping_and_status_are_json_lines(tmp_path):
    payload = (
        b'{"request_id":"hello","method":"hello"}\n'
        b'{"request_id":"ping","method":"ping"}\n'
        b'{"request_id":"status","method":"status"}\n'
    )

    result = run_ipc(tmp_path, payload)

    assert result.returncode == 0
    assert result.stderr == b""

    output = responses(result.stdout)
    assert [item["request_id"] for item in output] == [
        "hello", "ping", "status"
    ]
    assert all(item["protocol_version"] == 1 for item in output)
    assert all(item["ok"] for item in output)

    assert output[0]["result"]["schema_version"] == 3
    assert output[0]["result"]["application_version"]
    assert output[1]["result"] == {"pong": True}
    assert output[2]["result"]["database"]["exists"] is False
    assert not (tmp_path / "data" / "tracking.db").exists()


def test_malformed_and_unknown_requests_return_structured_errors(tmp_path):
    payload = (
        b"not-json\n"
        b'{"request_id":"missing"}\n'
        b'{"request_id":"unknown","method":"unknown"}\n'
        b'{"request_id":"invalid","method":42}\n'
        b"[]\n"
        b"\n"
        b'{"request_id":"valid","method":"ping"}\n'
    )

    result = run_ipc(tmp_path, payload)

    assert result.returncode == 0
    output = responses(result.stdout)

    assert [item["error"]["code"] for item in output[:6]] == [
        "invalid_json",
        "missing_method",
        "unknown_method",
        "invalid_request",
        "invalid_request",
        "empty_request",
    ]
    assert output[1]["request_id"] == "missing"
    assert output[2]["request_id"] == "unknown"
    assert output[6]["ok"] is True
    assert output[6]["request_id"] == "valid"


def test_invalid_utf8_returns_structured_error(tmp_path):
    result = run_ipc(tmp_path, b"\xff\n")

    assert result.returncode == 0
    output = responses(result.stdout)
    assert output[0]["error"]["code"] == "invalid_encoding"


def test_oversized_line_is_discarded_and_service_continues(tmp_path):
    oversized = b'{"request_id":"large","method":"ping"}' + (
        b" " * (1024 * 1024)
    )
    payload = oversized + b"\n" + b'{"request_id":"next","method":"ping"}\n'

    result = run_ipc(tmp_path, payload)

    assert result.returncode == 0
    output = responses(result.stdout)
    assert output[0]["error"]["code"] == "line_too_long"
    assert output[1]["ok"] is True
    assert output[1]["request_id"] == "next"


def test_legacy_print_cannot_corrupt_protocol_stdout(tmp_path):
    script = """
import io
import sys
import backend.ipc as ipc

class FakeStdin:
    buffer = io.BytesIO(b'{"request_id":"print-test","method":"ping"}\\n')

sys.stdin = FakeStdin()

def noisy_handler(request, jobs=None):
    print("legacy diagnostic")
    return {"pong": True}

ipc._handle_request = noisy_handler
ipc.main()
"""

    env = os.environ.copy()
    env["POLYSPAN_HOME"] = str(tmp_path)

    result = subprocess.run(
        [sys.executable, "-c", script],
        capture_output=True,
        cwd=ROOT,
        env=env,
        timeout=15,
    )

    assert result.returncode == 0
    output = responses(result.stdout)
    assert len(output) == 1
    assert output[0]["request_id"] == "print-test"
    assert output[0]["result"] == {"pong": True}
    assert b"legacy diagnostic" in result.stderr

