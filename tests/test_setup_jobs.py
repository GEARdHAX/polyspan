"""Tests for setup operations (`prepare_database`, `import_installation`, `import_client`) and their jobs/IPC."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
from contextlib import closing
from pathlib import Path

import pytest

from backend.application import setup
from backend.application.context import AppContext
from backend.application.db import latest_version, open_db
from backend.application.errors import Busy, NotFound, ValidationFailed
from backend.infrastructure.database import load_migrations, migrate
from backend.integrations.google import MAX_CLIENT_FILE_BYTES
from backend.jobs import store
from backend.jobs.manager import JobManager
from services.run_lock import RunLock
from services.tracking_store import TrackingStore

ROOT = Path(__file__).resolve().parents[1]

VALID_SECRET = "SUPER_SECRET_CLIENT_VALUE_98765"
VALID_CLIENT_ID = "1234567890-abcdef.apps.googleusercontent.com"
VALID_TOKEN_SECRET = "SUPER_SECRET_REFRESH_TOKEN_112233"
SECRET_EMAIL = "private-person@secret-company.test"


def _client_json(secret: str = VALID_SECRET, client_id: str = VALID_CLIENT_ID, kind: str = "installed") -> str:
    return json.dumps({
        kind: {
            "client_id": client_id,
            "client_secret": secret,
            "auth_uri": "https://accounts.google.com/o/oauth2/auth",
            "token_uri": "https://oauth2.googleapis.com/token",
        }
    })


def _make_home(tmp_path: Path, name: str = "home") -> AppContext:
    home = tmp_path / name
    home.mkdir(parents=True, exist_ok=True)
    return AppContext.load({
        "POLYSPAN_HOME": str(home),
        "POLYSPAN_ENV_FILE": str(home / ".env"),
        "TRACKING_DB_PATH": "data/tracking.db",
        "DRY_RUN": "true",
        "ENABLE_EMAIL_SENDING": "false",
    })


def _snapshot_tree(root: Path) -> dict[str, str]:
    out = {}
    for path in sorted(root.rglob("*")):
        if path.is_file():
            rel = path.relative_to(root).as_posix()
            out[rel] = hashlib.sha256(path.read_bytes()).hexdigest()
    return out


def _make_demo_source(tmp_path: Path, *, db_version: int = 2) -> Path:
    src = tmp_path / "old-polyspan"
    (src / "templates").mkdir(parents=True)
    (src / "assets").mkdir(parents=True)
    (src / "logs").mkdir(parents=True)
    (src / "data").mkdir(parents=True)

    (src / ".env").write_text("DRY_RUN=false\nENABLE_EMAIL_SENDING=true\nSECRET_ENV_VALUE=leak_me_not\n", encoding="utf-8")
    (src / "credentials.json").write_text(_client_json(), encoding="utf-8")
    (src / "token.json").write_text(json.dumps({
        "token": VALID_TOKEN_SECRET,
        "refresh_token": VALID_TOKEN_SECRET,
        "scopes": [],
    }), encoding="utf-8")
    (src / "tab_mapping.json").write_text('{"Sheet1": "intro"}\n', encoding="utf-8")
    (src / "logs" / "tracking.json").write_text('{"events": []}\n', encoding="utf-8")
    (src / "templates" / "intro.txt").write_text("Hello {{ first_name }}\n", encoding="utf-8")
    (src / "templates" / "intro_subject.txt").write_text("Quick hi\n", encoding="utf-8")
    (src / "templates" / "ignored.md").write_text("not a template\n", encoding="utf-8")
    (src / "assets" / "deck.pdf").write_bytes(b"%PDF-1.4\n%fake\n")

    db_path = str(src / "data" / "tracking.db")
    migrate(db_path, load_migrations()[:db_version])
    tracking = TrackingStore(db_path)
    _, reservation = tracking.reserve_send(
        f"Demo|{SECRET_EMAIL}", "Demo", 2, SECRET_EMAIL, "intro", "Quick hi", False,
    )
    tracking.finalize_sent(reservation["id"], "fake-msg-1")
    return src


def _assert_locks_released(ctx: AppContext, job_id: int | None = None) -> None:
    paths = [ctx.lock_path]
    if job_id is not None:
        paths.append(store.job_lock_path(ctx.home, job_id))
    for path in paths:
        lock = RunLock(path, timeout=2)
        with lock:
            pass


def _wait_for_job(manager: JobManager, job_id: int, timeout: float = 10.0) -> dict:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        job = manager.request("jobs.get", {"job_id": job_id})
        if job["status"] in ("succeeded", "failed", "cancelled", "interrupted"):
            return job
        time.sleep(0.05)
    pytest.fail(f"Timed out waiting for job {job_id}")


# -- setup.prepare_database unit tests -----------------------------------------

def test_prepare_database_new_and_idempotent(tmp_path):
    ctx = _make_home(tmp_path)
    first = setup.prepare_database(ctx)
    assert first["from_version"] == 0
    assert first["to_version"] == latest_version()
    assert len(first["applied"]) == latest_version()
    assert first["backup_path"] is None
    _assert_locks_released(ctx)

    second = setup.prepare_database(ctx)
    assert second["from_version"] == latest_version()
    assert second["to_version"] == latest_version()
    assert second["applied"] == []
    assert second["backup_path"] is None
    _assert_locks_released(ctx)


def test_prepare_database_upgrades_old_with_backup(tmp_path):
    ctx = _make_home(tmp_path)
    migrate(ctx.db_path, load_migrations()[:1])
    report = setup.prepare_database(ctx)
    assert report["from_version"] == 1
    assert report["to_version"] == latest_version()
    assert report["backup_path"] is not None
    assert Path(report["backup_path"]).is_file()
    _assert_locks_released(ctx)


def test_prepare_database_busy_when_locked(tmp_path, monkeypatch):
    ctx = _make_home(tmp_path)
    monkeypatch.setattr(setup, "LOCK_WAIT_SECONDS", 0.05)
    with RunLock(ctx.lock_path):
        with pytest.raises(Busy):
            setup.prepare_database(ctx)


# -- setup.import_installation unit tests --------------------------------------

def test_import_installation_copies_skips_preserves_source_and_never_copies_env(tmp_path):
    src = _make_demo_source(tmp_path, db_version=2)
    before = _snapshot_tree(src)
    ctx = _make_home(tmp_path)

    # Pre-create one existing file to verify we never overwrite.
    existing_tpl = Path(ctx.home, "templates", "intro.txt")
    existing_tpl.parent.mkdir(parents=True, exist_ok=True)
    existing_tpl.write_text("KEEP ME\n", encoding="utf-8")

    # Pre-create an empty DB to verify it is set aside, not deleted.
    setup.prepare_database(ctx)
    assert Path(ctx.db_path).is_file()

    stages = []
    result = setup.import_installation(ctx, str(src), progress=stages.append)

    assert _snapshot_tree(src) == before
    assert not Path(ctx.home, ".env").exists()
    assert existing_tpl.read_text(encoding="utf-8") == "KEEP ME\n"

    assert [s["stage"] for s in stages] == [
        "copying files",
        "copying the database",
        "upgrading the copied database",
    ]
    assert "credentials.json" in result["copied"]
    assert "token.json" not in result["copied"]
    assert not Path(ctx.token_file).exists()
    assert any(item["item"] == "token.json" for item in result["skipped"])
    assert "tab_mapping.json" in result["copied"]
    assert "logs/tracking.json" in result["copied"]
    assert "templates/intro_subject.txt" in result["copied"]
    assert "assets/deck.pdf" in result["copied"]
    assert "data/tracking.db" in result["copied"]
    assert ".env" not in result["copied"]
    assert "templates/ignored.md" not in result["copied"]

    assert {"item": "templates/intro.txt", "reason": "already exists in the home"} in result["skipped"]
    assert any(".env file was NOT copied" in n for n in result["notes"])
    assert any("empty database" in n for n in result["notes"])
    assert list(Path(ctx.db_path).parent.glob("tracking.db.empty-before-import-*"))

    # Copied DB was migrated to latest and kept its sent message.
    with closing(open_db(ctx.db_path, write=False)) as conn:
        assert conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0] == 1

    # No secrets or email addresses in result.
    blob = json.dumps(result)
    for forbidden in (VALID_SECRET, VALID_CLIENT_ID, VALID_TOKEN_SECRET, SECRET_EMAIL, "leak_me_not"):
        assert forbidden not in blob

    # Safety locks unchanged.
    reloaded = AppContext.load({"POLYSPAN_HOME": ctx.home, "POLYSPAN_ENV_FILE": ctx.env_file})
    assert reloaded.dry_run is True
    assert reloaded.sending_enabled is False
    _assert_locks_released(ctx)


def test_import_installation_skips_non_empty_db_and_validates_source(tmp_path):
    src = _make_demo_source(tmp_path, db_version=latest_version())
    ctx = _make_home(tmp_path)
    setup.prepare_database(ctx)
    tracking = TrackingStore(ctx.db_path)
    tracking.reserve_send("Existing|a@example.test", "Existing", 2, "a@example.test", "s", "b", False)

    result = setup.import_installation(ctx, str(src))
    assert "data/tracking.db" not in result["copied"]
    assert any(item["item"] == "data/tracking.db" for item in result["skipped"])

    with pytest.raises(NotFound):
        setup.import_installation(ctx, str(tmp_path / "does-not-exist"))
    with pytest.raises(NotFound):
        setup.import_installation(ctx, str(src / "credentials.json"))
    with pytest.raises(ValidationFailed):
        setup.import_installation(ctx, ctx.home)


# -- setup.import_client unit tests --------------------------------------------

def test_import_client_valid_identical_backup_and_no_secret_leak(tmp_path, caplog):
    ctx = _make_home(tmp_path)
    first_src = tmp_path / "client1.json"
    first_src.write_text(_client_json(secret=VALID_SECRET, client_id=VALID_CLIENT_ID), encoding="utf-8")
    second_src = tmp_path / "client2.json"
    second_src.write_text(_client_json(secret="OTHER_SECRET_444", client_id="other.apps.googleusercontent.com"),
                          encoding="utf-8")

    with caplog.at_level("DEBUG"):
        r1 = setup.import_client(ctx, str(first_src))
        assert r1 == {"imported": True, "unchanged": False, "backup_path": None}

        r2 = setup.import_client(ctx, str(first_src))
        assert r2 == {"imported": True, "unchanged": True, "backup_path": None}

        r3 = setup.import_client(ctx, str(second_src))
        assert r3["imported"] is True
        assert r3["unchanged"] is False
        assert r3["backup_path"] is not None
        assert Path(r3["backup_path"]).read_text(encoding="utf-8") == first_src.read_text(encoding="utf-8")

    combined = json.dumps([r1, r2, r3]) + caplog.text
    for secret in (VALID_SECRET, VALID_CLIENT_ID, "OTHER_SECRET_444", "other.apps.googleusercontent.com"):
        assert secret not in combined


def test_import_client_rejects_bad_oversized_binary_and_missing_files(tmp_path):
    ctx = _make_home(tmp_path)

    with pytest.raises(NotFound):
        setup.import_client(ctx, str(tmp_path / "missing.json"))
    with pytest.raises(NotFound):
        setup.import_client(ctx, str(tmp_path))

    oversized = tmp_path / "big.json"
    oversized.write_text(" " * (MAX_CLIENT_FILE_BYTES + 1), encoding="utf-8")
    with pytest.raises(ValidationFailed):
        setup.import_client(ctx, str(oversized))

    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{not json", encoding="utf-8")
    with pytest.raises(ValidationFailed):
        setup.import_client(ctx, str(bad_json))

    web_client = tmp_path / "web.json"
    web_client.write_text(_client_json(kind="web"), encoding="utf-8")
    with pytest.raises(ValidationFailed):
        setup.import_client(ctx, str(web_client))

    binary = tmp_path / "bin.json"
    binary.write_bytes(b"\xff\xfe\x00\x01")
    with pytest.raises(ValidationFailed):
        setup.import_client(ctx, str(binary))


# -- job runner & IPC integration tests ----------------------------------------

def test_jobs_prepare_database_new_old_current_and_busy(tmp_path, monkeypatch):
    ctx = _make_home(tmp_path)
    monkeypatch.setenv("POLYSPAN_HOME", ctx.home)
    monkeypatch.setenv("POLYSPAN_ENV_FILE", ctx.env_file)
    monkeypatch.setenv("TRACKING_DB_PATH", "data/tracking.db")

    # 1. Held RunLock on new DB returns BUSY.
    monkeypatch.setattr(setup, "LOCK_WAIT_SECONDS", 0.05)
    with RunLock(ctx.lock_path):
        with pytest.raises(Busy):
            JobManager().request("jobs.start", {"kind": "setup.prepare_database"})

    # 2. New DB via job.
    manager = JobManager()
    job_id = manager.request("jobs.start", {"kind": "setup.prepare_database"})["job_id"]
    job = _wait_for_job(manager, job_id)
    assert job["status"] == "succeeded"
    assert job["result"]["from_version"] == 0
    assert job["result"]["to_version"] == latest_version()
    assert job["result"]["backup_path"] is None
    _assert_locks_released(ctx, job_id)

    # 3. Current DB via job (already migrated).
    job_id2 = manager.request("jobs.start", {"kind": "setup.prepare_database"})["job_id"]
    job2 = _wait_for_job(manager, job_id2)
    assert job2["status"] == "succeeded"
    assert job2["result"]["from_version"] == latest_version()
    assert job2["result"]["applied"] == []
    _assert_locks_released(ctx, job_id2)

    # 4. Old DB via job creates backup first.
    old_ctx = _make_home(tmp_path, "old-home")
    migrate(old_ctx.db_path, load_migrations()[:1])
    monkeypatch.setenv("POLYSPAN_HOME", old_ctx.home)
    monkeypatch.setenv("POLYSPAN_ENV_FILE", old_ctx.env_file)
    old_manager = JobManager()
    job_id3 = old_manager.request("jobs.start", {"kind": "setup.prepare_database"})["job_id"]
    job3 = _wait_for_job(old_manager, job_id3)
    assert job3["status"] == "succeeded"
    assert job3["result"]["from_version"] == 1
    assert job3["result"]["to_version"] == latest_version()
    assert Path(job3["result"]["backup_path"]).is_file()
    _assert_locks_released(old_ctx, job_id3)


def test_jobs_import_installation_replaces_empty_db_and_releases_lock(tmp_path, monkeypatch):
    src = _make_demo_source(tmp_path, db_version=2)
    ctx = _make_home(tmp_path)
    monkeypatch.setenv("POLYSPAN_HOME", ctx.home)
    monkeypatch.setenv("POLYSPAN_ENV_FILE", ctx.env_file)
    monkeypatch.setenv("TRACKING_DB_PATH", "data/tracking.db")
    setup.prepare_database(ctx)

    manager = JobManager()
    job_id = manager.request("jobs.start", {
        "kind": "setup.import_installation",
        "params": {"source": str(src)},
    })["job_id"]
    job = _wait_for_job(manager, job_id)
    assert job["status"] == "succeeded"
    assert "data/tracking.db" in job["result"]["copied"]
    assert not Path(ctx.home, ".env").exists()
    assert job["progress"].get("stage") == "upgrading the copied database"
    _assert_locks_released(ctx, job_id)


def test_jobs_import_client_via_ipc_and_cancel_releases_lock(tmp_path, monkeypatch):
    ctx = _make_home(tmp_path)
    monkeypatch.setenv("POLYSPAN_HOME", ctx.home)
    monkeypatch.setenv("POLYSPAN_ENV_FILE", ctx.env_file)
    monkeypatch.setenv("TRACKING_DB_PATH", "data/tracking.db")
    setup.prepare_database(ctx)

    valid_file = tmp_path / "valid.json"
    valid_file.write_text(_client_json(secret=VALID_SECRET, client_id=VALID_CLIENT_ID), encoding="utf-8")
    invalid_file = tmp_path / "invalid.json"
    invalid_file.write_text(json.dumps({"installed": {"client_secret": VALID_SECRET}}), encoding="utf-8")

    # IPC run: import valid client, import invalid client, import missing file.
    env = {
        **os.environ,
        "POLYSPAN_HOME": ctx.home,
        "POLYSPAN_ENV_FILE": ctx.env_file,
        "TRACKING_DB_PATH": "data/tracking.db",
    }
    payload = "\n".join([
        json.dumps({"protocol_version": 1, "request_id": "h", "method": "hello", "params": {}}),
        json.dumps({"protocol_version": 1, "request_id": "s1", "method": "jobs.start",
                    "params": {"kind": "setup.import_client", "params": {"source": str(valid_file)}}}),
        "",
    ])
    proc = subprocess.run(
        [sys.executable, "-m", "backend.ipc"], cwd=ROOT, env=env,
        input=payload, text=True, capture_output=True, timeout=15, check=True,
    )
    job_id = json.loads(proc.stdout.splitlines()[1])["result"]["job_id"]
    manager = JobManager()
    done = _wait_for_job(manager, job_id)
    assert done["status"] == "succeeded"
    assert done["result"] == {"imported": True, "unchanged": False, "backup_path": None}
    assert VALID_SECRET not in proc.stdout
    assert VALID_SECRET not in proc.stderr
    assert VALID_CLIENT_ID not in proc.stdout
    assert VALID_CLIENT_ID not in proc.stderr
    assert VALID_SECRET not in json.dumps(done)
    _assert_locks_released(ctx, job_id)

    # Invalid file -> VALIDATION_FAILED
    bad_id = manager.request("jobs.start", {
        "kind": "setup.import_client",
        "params": {"source": str(invalid_file)},
    })["job_id"]
    bad_done = _wait_for_job(manager, bad_id)
    assert bad_done["status"] == "failed"
    assert bad_done["error"]["code"] == "VALIDATION_FAILED"
    assert VALID_SECRET not in json.dumps(bad_done)
    _assert_locks_released(ctx, bad_id)

    # Missing file -> NOT_FOUND
    missing_id = manager.request("jobs.start", {
        "kind": "setup.import_client",
        "params": {"source": str(tmp_path / "nope.json")},
    })["job_id"]
    missing_done = _wait_for_job(manager, missing_id)
    assert missing_done["status"] == "failed"
    assert missing_done["error"]["code"] == "NOT_FOUND"
    _assert_locks_released(ctx, missing_id)

    # Cancel while queued -> cancelled, lock released.
    with closing(open_db(ctx.db_path, write=True)) as conn:
        cancel_id = store.create(conn, "setup.import_client", {"source": str(valid_file)}, None)
    cancelled = manager.request("jobs.cancel", {"job_id": cancel_id})
    assert cancelled["status"] == "cancelled"
    _assert_locks_released(ctx, cancel_id)
