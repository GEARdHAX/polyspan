"""One place that opens SQLite connections, with the same pragmas the legacy `TrackingStore` uses."""

from __future__ import annotations

import os
import sqlite3
import time
from pathlib import Path


def _enable_wal(conn: sqlite3.Connection, attempts: int = 100, pause: float = 0.1) -> None:
    """Switch to WAL journaling. The pragma does not wait for a competing writer the way normal statements do, so a
    process that starts while another is creating the same database must retry instead of failing.
    The journal mode is stored in the database file: if another process wins the race it is already WAL."""
    for _ in range(attempts):
        try:
            conn.execute('PRAGMA journal_mode=WAL')
            return
        except sqlite3.OperationalError:
            time.sleep(pause)


def connect(db_path: str, *, timeout: float = 30.0, read_only: bool = False) -> sqlite3.Connection:
    """Open SQLite in autocommit mode.

    Read-only connections use SQLite URI mode=ro and query_only, so they cannot
    create a missing database or modify an existing one.
    """
    if read_only and db_path != ':memory:':
        uri = Path(db_path).resolve().as_uri() + '?mode=ro'
        conn = sqlite3.connect(uri, timeout=timeout, isolation_level=None, uri=True)
    else:
        if not read_only and db_path != ':memory:':
            os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
        conn = sqlite3.connect(db_path, timeout=timeout, isolation_level=None)

    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys=ON')

    if read_only:
        conn.execute('PRAGMA query_only=ON')
    else:
        _enable_wal(conn)

    return conn
