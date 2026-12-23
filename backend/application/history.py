"""Sending history in SQLite: contacts, campaign recipients and the send log, plus the queries the app shows.

The `messages` table (written by the sending engine) stays the record that prevents duplicate sends; the tables here
are the campaign view of the same events. Sent messages are linked to their campaign (`messages.campaign_id`).
"""

from __future__ import annotations

import os
import sqlite3
from typing import Any, Iterable, Optional

from backend.application.db import dumps, loads, now_iso
from services.outreach_service import EMAIL_RE

SUPPRESSED = {'SKIP_REPLIED_ELSEWHERE', 'SKIP_BOUNCED_ELSEWHERE', 'SKIP_SUPPRESSED_ELSEWHERE', 'FLAG_BOUNCED',
              'SKIP_RESPONDED', 'SKIP_UNSUBSCRIBED', 'SKIP_DO_NOT_TRACK', 'SKIP_NO_RECIPIENT'}
FINAL = {'sent', 'uncertain'}   # a later "skipped" never overwrites these on a campaign recipient


def classify(result: dict) -> tuple[str, str]:
    """(send_log status, campaign_recipients status) for one engine result row."""
    status = result.get('status')
    if status in ('SENT', 'SENT_STATUS_UPDATE_FAILED'):
        return 'sent', 'sent'
    if status == 'SEND_FAILED':
        return ('uncertain', 'uncertain') if result.get('uncertain') else ('failed', 'failed')
    if status in SUPPRESSED:
        return 'skipped', 'suppressed'
    return 'skipped', 'skipped'


def record_send_results(conn: sqlite3.Connection, campaign_id: int, job_id: Optional[int], worksheet: str,
                        results: Iterable[dict], ignore: set[str]) -> int:
    """Store one send run. Rows whose outcome was decided before the run (`ignore`) are not logged."""
    stamp = now_iso()
    written = 0
    conn.execute('BEGIN IMMEDIATE')
    try:
        for r in results:
            to = (r.get('to') or '').strip()
            if r.get('status') in ignore or not to or not EMAIL_RE.match(to):
                continue
            log_status, recipient_status = classify(r)
            email = to.casefold()
            conn.execute('INSERT OR IGNORE INTO contacts(normalized_email, contact_data, created_at) VALUES(?,?,?)',
                         (email, dumps({'worksheet': worksheet}), stamp))
            contact_id = conn.execute('SELECT id FROM contacts WHERE normalized_email=?', (email,)).fetchone()['id']
            existing = conn.execute('SELECT id, status FROM campaign_recipients WHERE campaign_id=? AND contact_id=?',
                                    (campaign_id, contact_id)).fetchone()
            if existing is None:
                recipient_id = conn.execute(
                    'INSERT INTO campaign_recipients(campaign_id, contact_id, status, last_attempt_at) VALUES(?,?,?,?)',
                    (campaign_id, contact_id, recipient_status, stamp)).lastrowid
            else:
                recipient_id = existing['id']
                keep = existing['status'] in FINAL and recipient_status in ('skipped', 'suppressed')
                if not keep:
                    conn.execute('UPDATE campaign_recipients SET status=?, last_attempt_at=? WHERE id=?',
                                 (recipient_status, stamp, recipient_id))
            conn.execute(
                'INSERT INTO send_log(campaign_id, recipient_id, status, provider_message_id, '
                'error_code, error_message, created_at, job_id) VALUES(?,?,?,?,?,?,?,?)',
                (campaign_id, recipient_id, log_status, r.get('message_id'), r.get('status'),
                 _short(r.get('detail')), stamp, job_id))
            if log_status == 'sent' and r.get('message_id'):
                conn.execute('UPDATE messages SET campaign_id=? WHERE gmail_message_id=? AND campaign_id IS NULL',
                             (campaign_id, r['message_id']))
            written += 1
        conn.execute('COMMIT')
    except BaseException:
        conn.execute('ROLLBACK')
        raise
    return written


def _short(detail: Any) -> Optional[str]:
    if not detail:
        return None
    from services.refresh import sanitize

    return sanitize(detail, limit=200)


# -- queries for the app ----------------------------------------------------------------------------------------------
def send_log(conn: sqlite3.Connection, campaign_id: Optional[int] = None, limit: int = 200) -> list[dict[str, Any]]:
    sql = ('SELECT l.id, l.campaign_id, c.name AS campaign, k.normalized_email AS email, l.status, l.error_code, '
           'l.error_message, l.provider_message_id, l.created_at, l.job_id FROM send_log l '
           'JOIN campaigns c ON c.id = l.campaign_id JOIN campaign_recipients r ON r.id = l.recipient_id '
           'JOIN contacts k ON k.id = r.contact_id')
    args: list[Any] = []
    if campaign_id is not None:
        sql += ' WHERE l.campaign_id=?'
        args.append(campaign_id)
    sql += ' ORDER BY l.id DESC LIMIT ?'
    args.append(limit)
    return [dict(r) for r in conn.execute(sql, args)]


def summary(conn: sqlite3.Connection) -> dict[str, Any]:
    """Counts over ALL sends (command line and app), and the sends that need a human decision."""
    states = {r['state']: r['n'] for r in conn.execute('SELECT state, COUNT(*) AS n FROM messages GROUP BY state')}
    uncertain = [dict(r) for r in conn.execute(
        "SELECT send_key, tab, row_no, recipient, state, created_at, campaign FROM messages "
        "WHERE state IN ('uncertain','sending') ORDER BY created_at DESC LIMIT 100")]
    by_log = {r['status']: r['n'] for r in conn.execute('SELECT status, COUNT(*) AS n FROM send_log GROUP BY status')}
    return {
        'messages': {'sent': states.get('sent', 0), 'uncertain': states.get('uncertain', 0),
                     'sending': states.get('sending', 0)},
        'campaign_log': {k: by_log.get(k, 0) for k in ('sent', 'failed', 'uncertain', 'skipped')},
        'needs_attention': uncertain,
    }


def runs(conn: sqlite3.Connection, campaign_id: Optional[int] = None, limit: int = 50) -> list[dict[str, Any]]:
    sql = ("SELECT j.id, j.kind, j.status, j.campaign_id, c.name AS campaign, j.created_at, j.finished_at, "
           "j.error_code, j.error_message, j.result FROM jobs j LEFT JOIN campaigns c ON c.id = j.campaign_id "
           "WHERE j.kind IN ('campaign.plan','campaign.send')")
    args: list[Any] = []
    if campaign_id is not None:
        sql += ' AND j.campaign_id=?'
        args.append(campaign_id)
    sql += ' ORDER BY j.id DESC LIMIT ?'
    args.append(limit)
    out = []
    for r in conn.execute(sql, args):
        result = loads(r['result'], {}) or {}
        item = {k: r[k] for k in ('id', 'kind', 'status', 'campaign_id', 'campaign', 'created_at', 'finished_at',
                                  'error_code', 'error_message')}
        item['summary'] = {k: result.get(k) for k in ('ready', 'sent', 'failed', 'uncertain', 'cancelled', 'attention')
                           if k in result}
        out.append(item)
    return out


LOG_FILES = {'app': 'execution.log', 'refresh': 'refresh.log', 'desktop': 'desktop.log', 'worker': 'worker.log'}


def tail_log(logs_dir: str, name: str, lines: int = 200) -> dict[str, Any]:
    """Last lines of one of Polyspan's log files, with email addresses and long tokens masked."""
    from services.refresh import EMAIL_LIKE, TOKEN_LIKE

    path = os.path.join(logs_dir, LOG_FILES[name])
    if not os.path.isfile(path):
        return {'name': name, 'path': path, 'exists': False, 'lines': []}
    with open(path, 'rb') as f:
        f.seek(0, os.SEEK_END)
        size = f.tell()
        f.seek(max(0, size - 256 * 1024))
        text = f.read().decode('utf-8', errors='replace')
    out = []
    for line in text.splitlines()[-lines:]:
        line = EMAIL_LIKE.sub('<email>', line)
        out.append(TOKEN_LIKE.sub('<redacted>', line)[:500])
    return {'name': name, 'path': path, 'exists': True, 'lines': out}
