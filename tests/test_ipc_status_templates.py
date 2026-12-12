import json
import os
import subprocess
import sys
from contextlib import closing
from pathlib import Path

from backend.application.db import open_db
from backend.application.templates import save_template
from backend.infrastructure.database import migrate

ROOT = Path(__file__).resolve().parents[1]


def _run_ipc(home, payload, *, extra_env=None):
    env = os.environ.copy()
    env["POLYSPAN_HOME"] = str(home)
    env["TRACKING_DB_PATH"] = "data/tracking.db"
    if extra_env:
        env.update(extra_env)
    return subprocess.run(
        [sys.executable, "-m", "backend.ipc"],
        input=payload,
        capture_output=True,
        cwd=ROOT,
        env=env,
        timeout=15,
    )


def _req(method, params=None, req_id=None):
    value = {
        "protocol_version": 1,
        "request_id": req_id or method,
        "method": method,
        "params": {} if params is None else params,
    }
    return json.dumps(value).encode() + b"\n"


def _responses(stdout):
    return [json.loads(line) for line in stdout.decode("utf-8").splitlines()]


def test_app_status_demo_home_never_exposes_secrets_or_writes_db(tmp_path):
    (tmp_path / ".polyspan-demo").write_text("demo", encoding="utf-8")
    (tmp_path / ".env").write_text(
        "DRY_RUN=true\nENABLE_EMAIL_SENDING=false\nSUPER_SECRET_API_KEY=do-not-leak-me\n"
        "GOOGLE_SHEET_ID=secret-sheet-id\n",
        encoding="utf-8",
    )
    (tmp_path / "credentials.json").write_text(
        json.dumps({"installed": {"client_id": "cid", "client_secret": "secret-client-val",
                                  "auth_uri": "https://a", "token_uri": "https://t"}}),
        encoding="utf-8",
    )
    (tmp_path / "token.json").write_text(
        json.dumps({"refresh_token": "secret-refresh-val", "scopes": []}),
        encoding="utf-8",
    )

    proc = _run_ipc(tmp_path, _req("hello") + _req("app.status"))
    assert proc.returncode == 0
    hello, status = _responses(proc.stdout)
    assert hello["ok"] and status["ok"]

    res = status["result"]
    assert res["home"] == str(tmp_path)
    assert res["demo"] is True
    assert res["safety"] == {"dry_run": True, "sending_enabled": False, "locks_open": False}
    assert res["database"]["exists"] is False
    assert res["google"]["client_ok"] is True
    assert res["google"]["signed_in"] is True
    assert res["ready"] is False
    assert len(res["checks"]) == 4

    raw = proc.stdout.decode("utf-8")
    for secret in ("do-not-leak-me", "secret-sheet-id", "secret-client-val", "secret-refresh-val"):
        assert secret not in raw
    assert not (tmp_path / "data" / "tracking.db").exists()


def test_templates_list_empty_paging_and_sql_search(tmp_path):
    db_path = tmp_path / "data" / "tracking.db"
    migrate(str(db_path))
    with closing(open_db(str(db_path), write=True)) as conn:
        for idx, (name, desc) in enumerate([
            ("Alpha Outreach", "General intro"),
            ("Beta 100% Match", "Special _percent_ test"),
            ("Gamma Followup", "Follow up note"),
            ("Delta Pitch", "Founder pitch"),
        ], start=1):
            save_template(conn, {
                "name": name,
                "description": desc,
                "subject": f"Hello {{{{ name }}}} {idx}",
                "body": f"Body {{{{ company }}}} {idx}",
            })
        conn.commit()

    payload = (
        _req("hello")
        + _req("templates.list", {"limit": 2}, req_id="p1")
        + _req("templates.list", {"limit": 2, "cursor": 2}, req_id="p2")
        + _req("templates.list", {"search": "100%"}, req_id="s-pct")
        + _req("templates.list", {"search": "no-such-template"}, req_id="s-empty")
        + _req("templates.list", {"limit": 201}, req_id="too-many")
    )
    proc = _run_ipc(tmp_path, payload)
    assert proc.returncode == 0
    _, p1, p2, s_pct, s_empty, too_many = _responses(proc.stdout)

    assert p1["ok"] and p1["result"]["total"] == 4
    assert [t["name"] for t in p1["result"]["items"]] == ["Alpha Outreach", "Beta 100% Match"]
    assert p1["result"]["next_cursor"] == 2

    assert p2["ok"] and p2["result"]["total"] == 4
    assert [t["name"] for t in p2["result"]["items"]] == ["Delta Pitch", "Gamma Followup"]
    assert p2["result"]["next_cursor"] is None

    assert s_pct["ok"] and s_pct["result"]["total"] == 1
    assert [t["name"] for t in s_pct["result"]["items"]] == ["Beta 100% Match"]
    assert s_pct["result"]["next_cursor"] is None

    assert s_empty["ok"] and s_empty["result"] == {"items": [], "next_cursor": None, "total": 0}
    assert not too_many["ok"] and too_many["error"]["code"] == "VALIDATION_FAILED"


def test_templates_get_returns_full_template_and_not_found(tmp_path):
    db_path = tmp_path / "data" / "tracking.db"
    migrate(str(db_path))
    with closing(open_db(str(db_path), write=True)) as conn:
        saved = save_template(conn, {
            "name": "Founder Intro",
            "description": "Short intro",
            "subject": "Hi {{ first_name }}",
            "body": "Saw {{ company }} recently.",
        })
        conn.commit()

    proc = _run_ipc(
        tmp_path,
        _req("hello")
        + _req("templates.get", {"id": saved["id"]}, req_id="found")
        + _req("templates.get", {"id": 99999}, req_id="missing"),
    )
    assert proc.returncode == 0
    _, found, missing = _responses(proc.stdout)
    assert found["ok"]
    assert found["result"]["name"] == "Founder Intro"
    assert found["result"]["subject"] == "Hi {{ first_name }}"
    assert found["result"]["body"] == "Saw {{ company }} recently."
    assert found["result"]["variables"] == ["first_name", "company"]

    assert not missing["ok"]
    assert missing["error"]["code"] == "NOT_FOUND"
    assert "99999" not in missing["error"]["message"]


def test_templates_methods_do_not_create_missing_database(tmp_path):
    proc = _run_ipc(
        tmp_path,
        _req("hello") + _req("templates.list", {}, req_id="list") + _req("templates.get", {"id": 1}, req_id="get"),
    )
    assert proc.returncode == 0
    _, res_list, res_get = _responses(proc.stdout)
    assert not res_list["ok"] and res_list["error"]["code"] == "CONFLICT"
    assert not res_get["ok"] and res_get["error"]["code"] == "CONFLICT"
    assert not (tmp_path / "data" / "tracking.db").exists()
