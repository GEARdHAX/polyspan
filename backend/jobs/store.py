"""The `jobs` table: create, read, update. Used by the manager (desktop backend) and by the worker."""

from __future__ import annotations

import os
import sqlite3
from typing import Any, Optional

from backend.application.db import dumps, loads, now_iso
from backend.application.errors import Busy, NotFound
from backend.ipc_contracts import public_error
from backend.jobs import ACTIVE


def job_lock_path(home: str, job_id: int) -> str:
    return os.path.join(home, 'data', 'jobs', f'job-{job_id}.lock')


def public(row: sqlite3.Row, *, with_result: bool = True) -> dict[str, Any]:
    out = {
        'id': row['id'], 'kind': row['kind'], 'status': row['status'], 'campaign_id': row['campaign_id'],
        'progress': loads(row['progress'], {}), 'cancel_requested': bool(row['cancel_requested']),
        'error': public_error(row['error_code']) if row['error_code'] else None,
        'created_at': row['created_at'], 'started_at': row['started_at'], 'finished_at': row['finished_at'],
    }
    if with_result:
        out['result'] = None if out['error'] else loads(row['result'], None)
    return out


def get(conn: sqlite3.Connection, job_id: int) -> sqlite3.Row:
    row = conn.execute('SELECT * FROM jobs WHERE id=?', (job_id,)).fetchone()
    if row is None:
        raise NotFound(f'job {job_id} does not exist')
    return row


def create(conn: sqlite3.Connection, kind: str, params: dict, campaign_id: Optional[int]) -> int:
    """Insert a queued job, refusing while another job is queued or running (one job at a time)."""
    stamp = now_iso()
    conn.execute('BEGIN IMMEDIATE')
    try:
        active = conn.execute(f"SELECT id, kind FROM jobs WHERE status IN {ACTIVE!r} LIMIT 1").fetchone()
        if active:
            raise Busy(f"Another task is still running ({active['kind']}, job {active['id']}). Wait for it or stop it.",
                       {'job_id': active['id']})
        job_id = conn.execute(
            'INSERT INTO jobs(kind, campaign_id, status, params, progress, created_at, updated_at) '
            "VALUES(?,?,'queued',?,'{}',?,?)", (kind, campaign_id, dumps(params), stamp, stamp)).lastrowid
        conn.execute('COMMIT')
    except BaseException:
        conn.execute('ROLLBACK')
        raise
    return job_id


def set_running(conn: sqlite3.Connection, job_id: int, pid: int) -> bool:
    stamp = now_iso()
    cur = conn.execute("UPDATE jobs SET status='running', pid=?, started_at=?, updated_at=? "
                       "WHERE id=? AND status='queued'", (pid, stamp, stamp, job_id))
    return cur.rowcount == 1


def set_progress(conn: sqlite3.Connection, job_id: int, progress: dict) -> None:
    encoded = dumps(progress)
    conn.execute("UPDATE jobs SET progress=?, updated_at=? WHERE id=? AND status='running' AND progress!=?",
                 (encoded, now_iso(), job_id, encoded))


def finish(conn: sqlite3.Connection, job_id: int, status: str, *, result: Any = None, code: Optional[str] = None,
           message: Optional[str] = None) -> None:
    conn.execute('BEGIN IMMEDIATE')
    try:
        row = get(conn, job_id)
        if row['status'] in ACTIVE:
            mark_pending_reservation(conn, job_id)
            stamp = now_iso()
            conn.execute(
                'UPDATE jobs SET status=?, result=?, error_code=?, error_message=?, finished_at=?, updated_at=? '
                'WHERE id=?',
                (status, dumps(result) if result is not None else None, code, message, stamp, stamp, job_id))
        conn.execute('COMMIT')
    except BaseException:
        conn.execute('ROLLBACK')
        raise


def mark_pending_reservation(conn: sqlite3.Connection, job_id: int) -> None:
    """The caller holds the job's liveness lock (or is its worker) and a write transaction."""
    conn.execute(
        "UPDATE messages SET state='uncertain' WHERE state='sending' AND id="
        "(SELECT json_extract(params, '$._reservation_id') FROM jobs WHERE id=?)", (job_id,))


def track_reservation(conn: sqlite3.Connection, job_id: int, message_id: int) -> None:
    # In the same transaction as the reservation, before the Gmail call.
    mark_pending_reservation(conn, job_id)
    conn.execute("UPDATE jobs SET params=json_set(params, '$._reservation_id', ?) WHERE id=?", (message_id, job_id))


def interrupt(conn: sqlite3.Connection, job_id: int) -> None:
    finish(conn, job_id, 'interrupted', code='INTERRUPTED',
           message='The worker stopped unexpectedly. Any unresolved send needs manual review.')


def request_cancel(conn: sqlite3.Connection, job_id: int) -> None:
    stamp = now_iso()
    conn.execute(
        "UPDATE jobs SET cancel_requested=1, updated_at=?, "
        "status=CASE WHEN status='queued' THEN 'cancelled' ELSE status END, "
        "finished_at=CASE WHEN status='queued' THEN ? ELSE finished_at END "
        "WHERE id=? AND status IN ('queued','running') AND cancel_requested=0", (stamp, stamp, job_id))


def active(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute(f'SELECT * FROM jobs WHERE status IN {ACTIVE!r} ORDER BY id').fetchall()


def recent(conn: sqlite3.Connection, limit: int, cursor: int | None = None) -> list[sqlite3.Row]:
    if cursor is None:
        return conn.execute('SELECT * FROM jobs ORDER BY id DESC LIMIT ?', (limit,)).fetchall()
    return conn.execute('SELECT * FROM jobs WHERE id<? ORDER BY id DESC LIMIT ?', (cursor, limit)).fetchall()
