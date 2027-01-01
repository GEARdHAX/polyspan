"""Tests for the read-only `followups` report command (issue #63)."""
from datetime import datetime, timedelta, timezone
import os
import subprocess
import sys

import pytest

from services.reports import build_followups, format_followups
from services.tracking_store import TrackingStore, iso


def _make_store(tmp_path, now):
    store = TrackingStore(str(tmp_path / 'tracking.db'), clock=lambda: now)
    store.init()
    return store


def _add_sent(
    store, *, tab, row_no, recipient, sent_at, tracking_enabled=True, opened=False, reply=False, bounce=False
):
    status, row = store.reserve_send(
        send_key=f'{tab}|{recipient.lower()}',
        tab=tab,
        row_no=row_no,
        recipient=recipient.lower(),
        campaign='camp',
        subject='Hello',
        tracking_enabled=tracking_enabled,
    )
    assert status == 'reserved'
    msg_id = row['id']
    store.finalize_sent(msg_id, f'gm-{msg_id}', f'th-{msg_id}')
    with store._tx() as c:
        c.execute('UPDATE messages SET sent_at=? WHERE id=?', (iso(sent_at) if sent_at else None, msg_id))
    if opened:
        open_at = sent_at + timedelta(hours=1)
        with store._tx() as c:
            c.execute(
                "INSERT INTO events(message_id, type, occurred_at, suspect, dedupe_key) VALUES(?, 'open', ?, 0, ?)",
                (msg_id, iso(open_at), f'open-{msg_id}'),
            )
    if reply:
        with store._tx() as c:
            c.execute(
                "INSERT INTO events(message_id, type, occurred_at, suspect, dedupe_key) VALUES(?, 'reply', ?, 0, ?)",
                (msg_id, iso(sent_at + timedelta(days=1)), f'reply-{msg_id}'),
            )
    if bounce:
        with store._tx() as c:
            c.execute(
                "INSERT INTO events(message_id, type, occurred_at, suspect, dedupe_key) VALUES(?, 'bounce', ?, 0, ?)",
                (msg_id, iso(sent_at + timedelta(hours=2)), f'bounce-{msg_id}'),
            )
    return msg_id


def test_followups_filters_age_replies_bounces_and_sorts_oldest_first(tmp_path):
    now = datetime(2027, 1, 1, 12, 0, tzinfo=timezone.utc)
    store = _make_store(tmp_path, now)

    _add_sent(store, tab='01 - Main', row_no=2, recipient='recent@example.com', sent_at=now - timedelta(days=3))
    _add_sent(
        store, tab='01 - Main', row_no=3, recipient='ten@example.com', sent_at=now - timedelta(days=10), opened=True
    )
    _add_sent(store, tab='01 - Main', row_no=4, recipient='twelve@example.com', sent_at=now - timedelta(days=12))
    _add_sent(
        store, tab='01 - Main', row_no=5, recipient='replied@example.com', sent_at=now - timedelta(days=10), reply=True
    )
    _add_sent(
        store, tab='01 - Main', row_no=6, recipient='bounced@example.com', sent_at=now - timedelta(days=10), bounce=True
    )
    _add_sent(store, tab='01 - Main', row_no=7, recipient='undated@example.com', sent_at=None)

    items, notes = build_followups(store, days=7)

    assert [(i['recipient'], i['days_since_sent'], i['opened']) for i in items] == [
        ('twelve@example.com', 12, False),
        ('ten@example.com', 10, True),
    ]
    assert any('no send timestamp' in n for n in notes)

    out = format_followups(items, notes)
    assert 'twelve@example.com' in out
    assert 'ten@example.com' in out
    assert 'yes' in out and 'no' in out


def test_followups_marks_recipient_sent_in_two_tabs_without_duplicating(tmp_path):
    now = datetime(2027, 1, 1, 12, 0, tzinfo=timezone.utc)
    store = _make_store(tmp_path, now)

    _add_sent(store, tab='01 - Main', row_no=2, recipient='dual@example.com', sent_at=now - timedelta(days=14))
    _add_sent(store, tab='Follow-up', row_no=9, recipient='dual@example.com', sent_at=now - timedelta(days=8))
    _add_sent(
        store, tab='01 - Main', row_no=3, recipient='replied-elsewhere@example.com', sent_at=now - timedelta(days=14)
    )
    _add_sent(
        store,
        tab='Follow-up',
        row_no=10,
        recipient='replied-elsewhere@example.com',
        sent_at=now - timedelta(days=8),
        reply=True,
    )

    items, notes = build_followups(store, days=7)
    assert len(items) == 1
    assert items[0]['tab'] == '01 - Main'
    assert items[0]['other_tabs'] == ['Follow-up']
    assert 'also in: Follow-up' in format_followups(items, notes)

    filtered, _ = build_followups(store, days=7, tab='01 - Main')
    assert len(filtered) == 1
    assert filtered[0]['other_tabs'] == ['Follow-up']


def test_followups_rejects_non_positive_days(tmp_path):
    now = datetime(2027, 1, 1, 12, 0, tzinfo=timezone.utc)
    store = _make_store(tmp_path, now)

    for bad in (0, -5, True, '7'):
        with pytest.raises(ValueError, match='positive integer'):
            build_followups(store, days=bad)


@pytest.mark.parametrize('bad_days', ['0', '-3', 'abc'])
def test_followups_cli_rejects_invalid_days(tmp_path, bad_days):
    env = dict(os.environ, POLYSPAN_HOME=str(tmp_path))
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    proc = subprocess.run(
        [sys.executable, 'run.py', 'followups', '--days', bad_days],
        cwd=repo_root,
        env=env,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 2
    assert 'error' in proc.stderr.lower()


def test_followups_cli_missing_db_is_read_only(tmp_path):
    env = dict(os.environ, POLYSPAN_HOME=str(tmp_path))
    repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    proc = subprocess.run(
        [sys.executable, 'run.py', 'followups', '--days', '7'],
        cwd=repo_root,
        env=env,
        capture_output=True,
        text=True,
    )
    assert proc.returncode == 0
    assert 'No follow-ups due.' in proc.stdout
    assert not (tmp_path / 'data' / 'tracking.db').exists()
