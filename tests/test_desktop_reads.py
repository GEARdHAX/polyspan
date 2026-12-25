import json
import os
import subprocess
import sys
from pathlib import Path

from backend.application.db import open_db
from backend.infrastructure.database import migrate
from services.run_lock import RunLock


def call(home, *queries):
    requests = [('hello', {}), *queries]
    payload = ''.join(
        json.dumps({'protocol_version': 1, 'request_id': str(i), 'method': method, 'params': params}) + '\n'
        for i, (method, params) in enumerate(requests)
    )
    env = dict(
        os.environ,
        POLYSPAN_HOME=str(home),
        POLYSPAN_ENV_FILE=str(home / '.env'),
        TRACKING_DB_PATH='fixture.db',
        DRY_RUN='true',
        ENABLE_EMAIL_SENDING='false',
        GMAIL_TOKEN_FILE='secret-token.json',
        GOOGLE_CREDENTIALS_FILE='secret-client.json',
    )
    proc = subprocess.run(
        [sys.executable, '-B', '-m', 'backend.ipc', '--read-only'],
        env=env,
        input=payload,
        text=True,
        timeout=15,
        capture_output=True,
        check=True,
        cwd=Path(__file__).resolve().parents[1],
    )
    assert 'secret-' not in proc.stdout and 'fixture.db' not in proc.stdout
    replies = [json.loads(line) for line in proc.stdout.splitlines()]
    assert len(replies) == len(requests) and replies[0]['ok']
    return replies[1:]


def test_status_missing_database_and_no_job_dispatch(tmp_path):
    status, missing, blocked, invalid = call(
        tmp_path,
        ('app.status', {}),
        ('templates.list', {}),
        ('jobs.start', {'kind': 'auth.sign_in'}),
        ('templates.list', {'limit': 51}),
    )
    assert status['result']['safety'] == {'dry_run': True, 'sending_enabled': False}
    assert not status['result']['ready']
    assert not missing['ok']
    assert blocked['error']['code'] == 'UNKNOWN_METHOD'
    assert invalid['error']['code'] == 'VALIDATION_FAILED'
    assert not list(tmp_path.iterdir())


def test_database_reads_are_paged_and_filtered(tmp_path):
    path = str(tmp_path / 'fixture.db')
    migrate(path)
    conn = open_db(path, write=True)
    conn.executemany(
        "INSERT INTO templates(name,subject,body,created_at,updated_at) VALUES(?,?,'private','a','b')",
        [('Zulu', 'Test'), ('Alpha', '100%'), ('Bravo', 'test')],
    )
    conn.close()
    original = Path(path).read_bytes()
    first, second, literal = call(
        tmp_path,
        ('templates.list', {'limit': 1, 'search': 'TEST'}),
        ('templates.list', {'limit': 1, 'cursor': 1, 'search': 'test'}),
        ('templates.list', {'search': '%'}),
    )
    assert first['result']['items'][0]['name'] == 'Bravo'
    assert first['result']['items'][0]['id'] == 3
    assert first['result']['total'] == 2 and first['result']['next_cursor'] == 1
    assert second['result']['items'][0]['name'] == 'Zulu' and second['result']['next_cursor'] is None
    assert literal['result']['total'] == 1
    assert 'body' not in first['result']['items'][0]
    assert Path(path).read_bytes() == original


def test_desktop_omits_provider_details_and_private_tracking_errors(tmp_path, monkeypatch):
    monkeypatch.setenv('TRACKING_ENABLED', 'true')
    monkeypatch.setenv('TRACKING_BASE_URL', 'secret-invalid-url')
    token = tmp_path / 'secret-token.json'
    token.write_text(json.dumps({'token': 'secret-content', 'scopes': []}), encoding='utf-8')
    status, blocked = call(tmp_path, ('app.status', {}), ('status', {}))
    assert blocked['error']['code'] == 'UNKNOWN_METHOD'
    result = status['result']
    assert set(result) == {'checks', 'safety', 'ready', 'busy', 'env_file'}
    assert result['busy'] is False
    assert result['env_file'] == str(tmp_path / '.env')
    tracking = next(item for item in result['checks'] if item['id'] == 'tracking')
    assert not tracking['ok']
    assert tracking['message'] == 'Check the tracking settings.'
    assert list(tmp_path.iterdir()) == [token]


def test_status_reports_busy_only_while_run_lock_is_held(tmp_path):
    lock_path = tmp_path / 'data' / 'polyspan.lock'
    (idle,) = call(tmp_path, ('app.status', {}))
    assert idle['result']['busy'] is False
    assert not lock_path.exists()

    with RunLock(str(lock_path)):
        (busy,) = call(tmp_path, ('app.status', {}))
        assert busy['result']['busy'] is True
        probe = RunLock(str(lock_path))
        assert not probe.acquire()

    (released,) = call(tmp_path, ('app.status', {}))
    assert released['result']['busy'] is False
