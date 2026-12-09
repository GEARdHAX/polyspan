"""Task 1: versioned SQLite migrations. Offline, no Google, nothing can be sent."""

import glob
import os
import sqlite3
import subprocess
import sys
import threading
from dataclasses import replace

import pytest

import main
from backend.cli import handle_db
from backend.infrastructure.database import (
    ChecksumMismatchError,
    MigrationError,
    SchemaTooNewError,
    load_migrations,
    migrate,
    status,
)
from backend.infrastructure.database import migrations as mig
from backend.infrastructure.database.connection import connect
from services.tracking_store import SCHEMA, TrackingStore
from tests.test_tracking_core import send

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LATEST = 3  # number of migration files in backend/infrastructure/migrations
NEW_TABLES = {
    'data_sources',
    'data_source_resources',
    'templates',
    'template_variables',
    'campaigns',
    'column_mappings',
    'campaign_steps',
    'contacts',
    'campaign_recipients',
    'send_log',
    'schema_migrations',
}


def make_legacy_db(path):
    """A database exactly as the current sender leaves it: created by TrackingStore, with real-looking history."""
    store = TrackingStore(path)
    store.init()
    for i, to in enumerate(['a@x.com', 'b@x.com', 'c@x.com'], start=2):
        m = send(store, key=f'T|{to}', tab='T', row=i, to=to, gid=f'g{i}', tid=f't{i}')
        store.add_event(m['id'], 'reply' if i == 2 else 'open', store.clock(), f's{i}', {'n': i}, f'k{i}')
    return store


def dump_legacy(path):
    """Every row of the four legacy tables, ignoring the two columns migration 2 adds to `messages`."""
    conn = sqlite3.connect(path)
    try:
        out = {}
        for table in ('meta', 'messages', 'links', 'events'):
            cols = [r[1] for r in conn.execute(f'PRAGMA table_info({table})') if r[1] not in ('campaign_id', 'step_id')]
            out[table] = sorted(conn.execute(f'SELECT {",".join(cols)} FROM {table}').fetchall())
        return out
    finally:
        conn.close()


def tables(path):
    conn = sqlite3.connect(path)
    try:
        return {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    finally:
        conn.close()


# ---- the migration files themselves ------------------------------------------------------------------------------
def test_the_frozen_baseline_is_exactly_the_legacy_schema():
    assert load_migrations()[0].statements == mig.split_statements(SCHEMA)


def test_files_are_numbered_without_gaps(tmp_path):
    (tmp_path / '0001_a.sql').write_text('CREATE TABLE a(x);')
    (tmp_path / '0003_c.sql').write_text('CREATE TABLE c(x);')
    with pytest.raises(MigrationError, match='without gaps'):
        load_migrations(tmp_path)


def test_split_statements_understands_strings_and_comments():
    sql = "-- note; with semicolon\nINSERT INTO t VALUES('a;b');\nCREATE TABLE u(x);\n-- trailing comment\n"
    assert mig.split_statements(sql) == ("-- note; with semicolon\nINSERT INTO t VALUES('a;b');", 'CREATE TABLE u(x);')
    with pytest.raises(MigrationError, match='incomplete'):
        mig.split_statements('CREATE TABLE broken(')


# ---- a new database -----------------------------------------------------------------------------------------------
def test_a_new_database_reaches_the_latest_version(tmp_path):
    path = str(tmp_path / 'new.db')
    report = migrate(path)
    assert (report.from_version, report.to_version, report.backup_path) == (0, LATEST, None)
    assert report.applied == ('0001_baseline', '0002_campaign_engine', '0003_jobs')
    assert NEW_TABLES <= tables(path)
    conn = connect(path)
    assert conn.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
    assert conn.execute('PRAGMA foreign_key_check').fetchall() == []
    assert [(r['version'], r['name']) for r in conn.execute('SELECT * FROM schema_migrations ORDER BY version')] == [
        (1, 'baseline'),
        (2, 'campaign_engine'),
        (3, 'jobs'),
    ]
    conn.close()


def test_running_twice_changes_nothing_and_makes_no_backup(tmp_path):
    path = str(tmp_path / 'db.sqlite')
    migrate(path)
    before = sorted(os.listdir(tmp_path))
    report = migrate(path)
    assert report.applied == () and report.backup_path is None
    assert sorted(os.listdir(tmp_path)) == before


# ---- an existing database: the history must survive ---------------------------------------------------------------
def test_an_existing_database_keeps_every_row_and_is_backed_up_first(tmp_path):
    path = str(tmp_path / 'tracking.db')
    make_legacy_db(path)
    before = dump_legacy(path)
    assert before['messages'] and before['events']
    report = migrate(path)
    assert report.from_version == 0 and report.to_version == LATEST
    assert dump_legacy(path) == before  # nothing in the old tables changed
    conn = sqlite3.connect(path)
    linked = conn.execute('SELECT COUNT(*) FROM messages WHERE campaign_id IS NOT NULL OR step_id IS NOT NULL')
    assert linked.fetchone()[0] == 0
    conn.close()
    assert report.backup_path and '.bak-v0-' in report.backup_path
    assert dump_legacy(report.backup_path) == before  # the backup holds the pre-migration data
    assert 'schema_migrations' not in tables(report.backup_path)


def test_a_backup_failure_means_nothing_is_migrated(tmp_path, monkeypatch):
    path = str(tmp_path / 'tracking.db')
    make_legacy_db(path)
    before = dump_legacy(path)

    def refuse(*args, **kwargs):
        raise MigrationError('disk full')

    monkeypatch.setattr(mig, '_backup', refuse)
    with pytest.raises(MigrationError, match='disk full'):
        migrate(path)
    assert 'schema_migrations' not in tables(path) and 'campaigns' not in tables(path)
    assert dump_legacy(path) == before


def test_the_legacy_store_keeps_working_and_old_duplicate_keys_still_block(tmp_path):
    path = str(tmp_path / 'tracking.db')
    make_legacy_db(path)
    migrate(path)
    store = TrackingStore(path)
    store.init()  # CREATE IF NOT EXISTS: must be a no-op now
    state, row = store.reserve_send('T|a@x.com', 'T', 2, 'a@x.com', 'camp', 'subject', False)
    assert state == 'sent'  # the existing tab|email key still blocks a repeat
    state, _ = store.reserve_send('T|new@x.com', 'T', 9, 'new@x.com', 'camp', 'subject', False)
    assert state == 'reserved'
    assert len(store.message_rows()) == 4
    assert store.blocked_reason('a@x.com') == 'REPLIED'


# ---- safety refusals ----------------------------------------------------------------------------------------------
def test_a_failing_migration_is_rolled_back_completely(tmp_path):
    path = str(tmp_path / 'db.sqlite')
    base = load_migrations()[0]
    statements = ('CREATE TABLE half_made(x)', 'INSERT INTO half_made VALUES(1)', 'THIS IS NOT SQL;')
    broken = mig.Migration(2, 'broken', statements)
    with pytest.raises(MigrationError, match='rolled back'):
        migrate(path, [base, broken])
    assert 'half_made' not in tables(path)  # the statements before the failure were undone
    assert status(path, [base, broken])['current'] == 1  # version 1 stays applied, version 2 does not


def test_a_database_newer_than_the_code_is_refused(tmp_path):
    path = str(tmp_path / 'db.sqlite')
    migrate(path)
    old_code = load_migrations()[:1]
    with pytest.raises(SchemaTooNewError, match='newer Polyspan'):
        migrate(path, old_code)
    with pytest.raises(SchemaTooNewError):
        status(path, old_code)
    assert status(path)['current'] == LATEST  # untouched


def test_an_edited_applied_migration_is_refused(tmp_path):
    path = str(tmp_path / 'db.sqlite')
    migrate(path)
    edited = load_migrations()
    edited[1] = replace(edited[1], statements=edited[1].statements + ('CREATE TABLE sneaky(x)',))
    with pytest.raises(ChecksumMismatchError, match='never edit an applied migration'):
        migrate(path, edited)
    assert 'sneaky' not in tables(path)


def test_a_gap_in_the_recorded_history_is_refused(tmp_path):
    path = str(tmp_path / 'db.sqlite')
    migrate(path)
    conn = connect(path)
    conn.execute('DELETE FROM schema_migrations WHERE version=1')
    conn.close()
    with pytest.raises(MigrationError, match='gap'):
        migrate(path)


def test_several_processes_starting_together_apply_each_migration_once(tmp_path):
    path = str(tmp_path / 'race.db')
    errors = []

    def run():
        try:
            migrate(path)
        except BaseException as exc:  # noqa: BLE001 - the test reports any failure
            errors.append(exc)

    threads = [threading.Thread(target=run) for _ in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(60)
    assert errors == []
    conn = connect(path)
    assert [
        r['version'] for r in conn.execute('SELECT version FROM schema_migrations ORDER BY version')
    ] == list(range(1, LATEST + 1))
    conn.close()


def test_status_never_writes(tmp_path):
    missing = str(tmp_path / 'absent.db')
    assert status(missing)['exists'] is False and not os.path.exists(missing)
    legacy = str(tmp_path / 'tracking.db')
    make_legacy_db(legacy)
    info = status(legacy)
    assert (info['exists'], info['current'], len(info['pending'])) == (True, 0, LATEST)
    assert 'schema_migrations' not in tables(legacy)  # looking did not migrate


# ---- the new tables enforce their rules ---------------------------------------------------------------------------
@pytest.fixture
def db(tmp_path):
    path = str(tmp_path / 'rules.db')
    migrate(path)
    conn = connect(path)
    yield conn
    conn.close()


def add(conn, sql, *args):
    return conn.execute(sql, args).lastrowid


def make_campaign(conn):
    t = add(conn, "INSERT INTO templates(name,subject,body,created_at,updated_at) VALUES('t','s','b','n','n')")
    c = add(conn, "INSERT INTO campaigns(name,template_id,created_at,updated_at) VALUES('c',?,'n','n')", t)
    return t, c


def test_constraints_reject_bad_values(db):
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            'INSERT INTO templates(name,subject,body,content_format,created_at,updated_at) '
            "VALUES('x','s','b','markdown','n','n')"
        )
    t, _ = make_campaign(db)
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(
            "INSERT INTO campaigns(name,template_id,status,created_at,updated_at) VALUES('d',?, 'sent','n','n')", (t,)
        )
    with pytest.raises(sqlite3.IntegrityError):  # unknown template: foreign keys are enforced
        db.execute("INSERT INTO template_variables(template_id,variable_name) VALUES(999,'x')")


def test_a_contact_can_be_in_a_campaign_only_once_and_emails_are_unique(db):
    _, c = make_campaign(db)
    contact = add(db, "INSERT INTO contacts(normalized_email,created_at) VALUES('a@x.com','n')")
    add(db, 'INSERT INTO campaign_recipients(campaign_id,contact_id) VALUES(?,?)', c, contact)
    with pytest.raises(sqlite3.IntegrityError):
        db.execute('INSERT INTO campaign_recipients(campaign_id,contact_id) VALUES(?,?)', (c, contact))
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("INSERT INTO contacts(normalized_email,created_at) VALUES('a@x.com','n')")


def test_variables_go_with_their_template_but_send_history_protects_its_campaign(db):
    t, c = make_campaign(db)
    add(db, 'INSERT INTO column_mappings(campaign_id,variable_name,source_column) VALUES(?,?,?)', c, 'name', 'Name')
    with pytest.raises(sqlite3.IntegrityError):  # a template in use cannot be deleted
        db.execute('DELETE FROM templates WHERE id=?', (t,))
    contact = add(db, "INSERT INTO contacts(normalized_email,created_at) VALUES('a@x.com','n')")
    r = add(db, 'INSERT INTO campaign_recipients(campaign_id,contact_id) VALUES(?,?)', c, contact)
    add(db, "INSERT INTO send_log(campaign_id,recipient_id,status,created_at) VALUES(?,?,'dry_run','n')", c, r)
    with pytest.raises(sqlite3.IntegrityError):  # send history blocks deleting its campaign
        db.execute('DELETE FROM campaigns WHERE id=?', (c,))
    assert db.execute('SELECT COUNT(*) FROM send_log').fetchone()[0] == 1


def test_a_message_can_point_at_a_campaign_but_not_at_a_missing_one(db):
    _, c = make_campaign(db)
    ok = (
        'INSERT INTO messages(send_key,state,tracking_id,recipient,created_at,campaign_id) '
        "VALUES(?, 'sent', ?, 'a@x.com','n',?)"
    )
    db.execute(ok, ('c1|a@x.com|s1', 'tid1', c))
    with pytest.raises(sqlite3.IntegrityError):
        db.execute(ok, ('c9|a@x.com|s1', 'tid2', 999))
    with pytest.raises(sqlite3.IntegrityError):  # the legacy unique key rule is untouched
        db.execute(ok, ('c1|a@x.com|s1', 'tid3', c))


# ---- independence from sending and the command line ---------------------------------------------------------------
def test_importing_the_backend_cannot_load_anything_that_sends():
    code = (
        f'import sys; sys.path.insert(0, {ROOT!r}); import backend.cli, backend.infrastructure.database; '
        "bad = [m for m in sys.modules if m.startswith(('googleapiclient', 'google.oauth2')) "
        "or m in ('services.gmail_service', 'services.outreach_service', 'services.daily')]; print(bad)"
    )
    out = subprocess.run([sys.executable, '-I', '-c', code], capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-300:]
    assert out.stdout.strip() == '[]'


def test_db_command_reports_previews_and_applies(tmp_path, capsys):
    path = str(tmp_path / 'cli.db')
    assert handle_db('status', False, path) == 0
    assert 'no database yet' in capsys.readouterr().out
    assert handle_db('migrate', False, path) == 0
    assert 'preview only' in capsys.readouterr().out and not os.path.exists(path)
    assert handle_db('migrate', True, path) == 0
    assert f'migrated version 0 -> {LATEST}' in capsys.readouterr().out
    assert handle_db('migrate', True, path) == 0
    assert 'up to date' in capsys.readouterr().out
    assert handle_db('oops', False, path) == 2


def test_db_command_refuses_a_newer_database_with_a_clear_message(tmp_path, capsys):
    path = str(tmp_path / 'cli.db')
    migrate(path)
    conn = connect(path)
    conn.execute("INSERT INTO schema_migrations VALUES(99,'future','x','n')")
    conn.close()
    assert handle_db('migrate', True, path) == 1
    assert 'NOT MIGRATED' in capsys.readouterr().err


def test_run_py_db_status_works_from_the_main_entry_point(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv('TRACKING_DB_PATH', str(tmp_path / 'main.db'))
    monkeypatch.setattr(sys, 'argv', ['run.py', 'db', 'status'])
    with pytest.raises(SystemExit) as stop:
        main.main()
    assert stop.value.code == 0
    assert 'no database yet' in capsys.readouterr().out


def test_no_stray_backup_files_are_left_by_a_fresh_install(tmp_path):
    migrate(str(tmp_path / 'fresh.db'))
    assert glob.glob(str(tmp_path / '*.bak-*')) == []
