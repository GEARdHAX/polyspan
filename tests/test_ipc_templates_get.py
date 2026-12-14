import json
import os
import subprocess
import sys
from contextlib import closing

from backend.application.db import open_db
from backend.application.templates import save_template
from backend.infrastructure.database.migrations import migrate


def _req(method: str, params: dict | None = None, req_id: str = "r-1") -> str:
    return (
        json.dumps(
            {
                "protocol_version": 1,
                "request_id": req_id,
                "method": method,
                "params": params or {},
            }
        )
        + "\n"
    )


def _run_ipc(tmp_path, stdin_data: str, *, read_only: bool = False):
    env = dict(os.environ)
    env["POLYSPAN_HOME"] = str(tmp_path)
    env["TRACKING_DB_PATH"] = str(tmp_path / "data" / "tracking.db")
    cmd = [sys.executable, "-m", "backend.ipc"]
    if read_only:
        cmd.append("--read-only")
    return subprocess.run(
        cmd,
        input=stdin_data,
        text=True,
        capture_output=True,
        env=env,
        timeout=15,
    )


def _responses(stdout: str) -> list[dict]:
    return [json.loads(line) for line in stdout.strip().splitlines() if line.strip()]


def test_templates_get_returns_full_template_and_not_found(tmp_path):
    db_path = tmp_path / "data" / "tracking.db"
    migrate(str(db_path))
    with closing(open_db(str(db_path), write=True)) as conn:
        saved = save_template(
            conn,
            {
                "name": "Intro",
                "description": "Short intro",
                "subject": "Hi {{ first_name }}",
                "body": "Saw {{ company }} recently.",
            },
        )

    proc = _run_ipc(
        tmp_path,
        _req("hello")
        + _req("templates.get", {"id": saved["id"]}, req_id="found")
        + _req("templates.get", {"id": 99999}, req_id="missing"),
        read_only=True,
    )
    assert proc.returncode == 0
    _, found, missing = _responses(proc.stdout)

    assert found["ok"] is True
    assert found["result"]["id"] == saved["id"]
    assert found["result"]["name"] == "Intro"
    assert found["result"]["body"] == "Saw {{ company }} recently."
    assert found["result"]["variables"] == ["first_name", "company"]

    assert missing["ok"] is False
    assert missing["error"]["code"] == "NOT_FOUND"


def test_templates_get_does_not_create_missing_database(tmp_path):
    proc = _run_ipc(
        tmp_path,
        _req("hello") + _req("templates.get", {"id": 1}, req_id="get"),
        read_only=True,
    )
    assert proc.returncode == 0
    _, res_get = _responses(proc.stdout)

    assert res_get["ok"] is False
    assert res_get["error"]["code"] == "CONFLICT"
    assert not (tmp_path / "data" / "tracking.db").exists()
