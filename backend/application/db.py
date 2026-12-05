"""Opening the Polyspan database for the application layer.

Reads never create the database file (a missing database is reported as NOT_READY, so the user decides when it is
created), and every connection checks that the schema is at the version this code expects.
"""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from typing import Any, Optional

from backend.application.errors import NotReady
from backend.infrastructure.database import load_migrations
from backend.infrastructure.database.connection import connect


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def latest_version() -> int:
    return max(m.version for m in load_migrations())


def open_db(db_path: str, *, write: bool = False) -> sqlite3.Connection:
    """A connection to an existing, fully migrated database. Raises NotReady otherwise."""
    if not os.path.isfile(db_path):
        raise NotReady('The database has not been created yet. Use "Prepare database" on the start screen.')
    conn = connect(db_path, read_only=not write)
    try:
        has_history = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='schema_migrations'").fetchone()
        current = conn.execute('SELECT MAX(version) FROM schema_migrations').fetchone()[0] if has_history else 0
    except sqlite3.Error:
        conn.close()
        raise
    if (current or 0) < latest_version():
        conn.close()
        raise NotReady('The database needs an upgrade. Use "Prepare database" on the start screen '
                       '(a backup is made first).')
    return conn


def loads(text: Optional[str], default: Any = None) -> Any:
    if text is None or text == '':
        return default
    try:
        return json.loads(text)
    except ValueError:
        return default


def dumps(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)
