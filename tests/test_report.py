"""Regression tests for the report CLI command (issue #52)."""

import os
import subprocess
import sys
from pathlib import Path

from services.tracking_store import TrackingStore


REPO_ROOT = Path(__file__).resolve().parents[1]


def _run_report(home):
    env = dict(
        os.environ,
        POLYSPAN_HOME=str(home),
        TRACKING_DB_PATH=str(home / 'data' / 'tracking.db'),
        TRACKING_ENABLED='false',
    )
    return subprocess.run(
        [sys.executable, 'run.py', 'report'],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_report_empty_database(tmp_path):
    proc = _run_report(tmp_path)

    assert proc.returncode == 0, proc.stderr
    assert 'No sent messages match.' in proc.stdout
    assert 'Outreach Report: 0 sent, 0 pending.' not in proc.stdout


def test_report_populated_database(tmp_path):
    db_path = tmp_path / 'data' / 'tracking.db'
    db_path.parent.mkdir(parents=True)

    store = TrackingStore(str(db_path))
    store.init()

    for number in range(1, 4):
        recipient = f'user{number}@example.com'
        status, row = store.reserve_send(
            send_key=f'Test|{recipient}',
            tab='Test',
            row_no=number + 1,
            recipient=recipient,
            campaign='test-campaign',
            subject='Hello',
            tracking_enabled=False,
        )

        assert status == 'reserved'

        if number < 3:
            store.finalize_sent(
                row['id'],
                f'gm-{number}',
                f'th-{number}',
            )

    proc = _run_report(tmp_path)

    assert proc.returncode == 0, proc.stderr
    assert 'SENT' in proc.stdout

    rows = [
        line.split()
        for line in proc.stdout.splitlines()
        if line.startswith('ALL ')
    ]

    assert len(rows) == 1
    assert rows[0][1] == '2'
    assert 'Outreach Report: 0 sent, 0 pending.' not in proc.stdout


def test_delivered_unconfirmed_is_never_negative_when_bounced_message_also_has_reply():
    from services.reports import _summarise

    rows = [
        {
            'tracking_enabled': 1,
            'link_count': 0,
            'opens_total': 1,
            'opens_real': 1,
            'clicks_total': 0,
            'clicks_real': 0,
            'replies': 1,
            'bounces_perm': 1,
            'bounces_temp': 0,
        },
        {
            'tracking_enabled': 1,
            'link_count': 0,
            'opens_total': 0,
            'opens_real': 0,
            'clicks_total': 0,
            'clicks_real': 0,
            'replies': 0,
            'bounces_perm': 0,
            'bounces_temp': 0,
        },
    ]

    summary = _summarise(rows, {'bounce': True, 'reply': True})

    assert summary['sent'] == 2
    assert summary['delivered_confirmed'] == 1
    assert summary['bounced'] == 1
    assert summary['delivered_unconfirmed'] == 1
