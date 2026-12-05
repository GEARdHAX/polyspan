"""Versioned, additive SQLite migrations for the Polyspan database.

Rules (the database holds the only record of what was sent, so it must never be lost):

- Migrations are numbered SQL files in `backend/infrastructure/migrations/` (`0001_name.sql`, `0002_name.sql`, ...).
  Version 1 is a frozen copy of the legacy schema created by `TrackingStore.init()`, so an existing database and a new
  one both reach the same starting point. Migrations only ADD things; nothing here deletes or rewrites data.
- Each migration runs in its own transaction and is recorded in `schema_migrations` (version, name, checksum, time).
  If it fails it is rolled back completely and the database is exactly as it was.
- Before the first pending migration is applied to an existing database, a consistent copy is written next to it
  (`<db>.bak-v<version>-<timestamp>`). If the copy cannot be made, nothing is migrated.
- A database NEWER than this code, or one whose recorded checksums no longer match the files, is refused.
- Two processes can call `migrate` at the same time: each migration is applied under `BEGIN IMMEDIATE` and re-checked
  once the lock is held, so it is applied once.
"""

from __future__ import annotations

import hashlib
import os
import re
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Optional, Sequence

from backend.infrastructure.database.connection import connect

MIGRATIONS_DIR = Path(__file__).resolve().parents[1] / 'migrations'
FILE_RE = re.compile(r'^(\d{4})_([a-z0-9_]+)\.sql$')
HISTORY_SQL = (
    'CREATE TABLE IF NOT EXISTS schema_migrations('
    'version INTEGER PRIMARY KEY, name TEXT NOT NULL, checksum TEXT NOT NULL, applied_at TEXT NOT NULL)'
)


class MigrationError(RuntimeError):
    """A migration could not be applied (the database is unchanged by the failed step)."""


class SchemaTooNewError(MigrationError):
    """The database was migrated by a newer version of Polyspan than this code."""


class ChecksumMismatchError(MigrationError):
    """An already-applied migration file was edited after it ran."""


def split_statements(sql: str) -> tuple[str, ...]:
    """Split SQL into complete statements (sqlite3.complete_statement understands strings and comments)."""
    statements: list[str] = []
    buf = ''
    for line in sql.replace('\r\n', '\n').split('\n'):
        buf += line + '\n'
        if sqlite3.complete_statement(buf):
            if buf.strip():
                statements.append(buf.strip())
            buf = ''
    if re.sub(r'--[^\n]*', '', buf).strip():
        raise MigrationError('migration SQL ends with an incomplete statement')
    return tuple(statements)


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    statements: tuple[str, ...]

    @property
    def checksum(self) -> str:
        return hashlib.sha256('\n'.join(self.statements).encode('utf-8')).hexdigest()


@dataclass(frozen=True)
class MigrationReport:
    from_version: int
    to_version: int
    applied: tuple[str, ...]
    backup_path: Optional[str]


def load_migrations(directory: Path = MIGRATIONS_DIR) -> list[Migration]:
    """Read the numbered SQL files. Versions must start at 1 and have no gaps."""
    found: list[Migration] = []
    for path in sorted(Path(directory).iterdir()):
        match = FILE_RE.match(path.name)
        if match:
            text = path.read_text(encoding='utf-8')
            found.append(Migration(int(match.group(1)), match.group(2), split_statements(text)))
    if [m.version for m in found] != list(range(1, len(found) + 1)):
        raise MigrationError(f'migration files must be numbered 0001..000N without gaps: {[m.version for m in found]}')
    return found


def _has_table(conn: sqlite3.Connection, name: str) -> bool:
    return conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone() is not None


def applied_versions(conn: sqlite3.Connection) -> dict[int, tuple[str, str]]:
    """{version: (name, checksum)} recorded in the database; empty if it has never been migrated."""
    if not _has_table(conn, 'schema_migrations'):
        return {}
    return {
        r['version']: (r['name'], r['checksum'])
        for r in conn.execute('SELECT version, name, checksum FROM schema_migrations')
    }


def _check_history(done: dict[int, tuple[str, str]], migrations: Sequence[Migration]) -> None:
    known = {m.version: m for m in migrations}
    newer = sorted(v for v in done if v not in known)
    if newer:
        raise SchemaTooNewError(
            f'this database was migrated to version {max(done)} by a newer Polyspan; this code only knows up to '
            f'{max(known)}. Update Polyspan; the database was not changed.'
        )
    if sorted(done) != list(range(1, len(done) + 1)):
        raise MigrationError(f'recorded migration versions have a gap: {sorted(done)}')
    for version, (_name, checksum) in done.items():
        if known[version].checksum != checksum:
            raise ChecksumMismatchError(
                f'migration {version} ({known[version].name}) was changed after it was applied; '
                f'never edit an applied migration, add a new one. The database was not changed.'
            )


def _backup(conn: sqlite3.Connection, db_path: str, from_version: int, now: Callable[[], datetime]) -> str:
    stamp = now().strftime('%Y%m%d-%H%M%S')
    target = f'{db_path}.bak-v{from_version}-{stamp}'
    n = 1
    while os.path.exists(target):
        n += 1
        target = f'{db_path}.bak-v{from_version}-{stamp}-{n}'
    dest = sqlite3.connect(target)
    try:
        conn.backup(dest)  # consistent copy even while the database is in use
        if dest.execute('PRAGMA quick_check').fetchone()[0] != 'ok':
            raise MigrationError('the backup copy did not pass an integrity check; nothing was migrated')
    except sqlite3.Error as exc:
        raise MigrationError(f'could not back up the database ({exc}); nothing was migrated') from exc
    finally:
        dest.close()
    return target


def _apply_one(conn: sqlite3.Connection, migration: Migration, now: Callable[[], datetime]) -> bool:
    """Apply one migration atomically. Returns False if another process already applied it."""
    conn.execute('BEGIN IMMEDIATE')
    try:
        conn.execute(HISTORY_SQL)
        row = conn.execute('SELECT checksum FROM schema_migrations WHERE version=?', (migration.version,)).fetchone()
        if row is not None:  # someone else got the lock first
            if row['checksum'] != migration.checksum:
                raise ChecksumMismatchError(f'migration {migration.version} was applied with different contents')
            conn.execute('COMMIT')
            return False
        for statement in migration.statements:
            conn.execute(statement)
        conn.execute(
            'INSERT INTO schema_migrations(version, name, checksum, applied_at) VALUES(?,?,?,?)',
            (migration.version, migration.name, migration.checksum, now().isoformat(timespec='seconds')),
        )
        conn.execute('COMMIT')
        return True
    except sqlite3.Error as exc:
        if conn.in_transaction:
            conn.execute('ROLLBACK')
        raise MigrationError(
            f'migration {migration.version} ({migration.name}) failed and was rolled back: {exc}'
        ) from exc
    except BaseException:
        if conn.in_transaction:
            conn.execute('ROLLBACK')
        raise


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def migrate(
    db_path: str,
    migrations: Optional[Sequence[Migration]] = None,
    *,
    backup: bool = True,
    now: Callable[[], datetime] = _utcnow,
) -> MigrationReport:
    """Bring the database at `db_path` up to the latest version. Safe to call repeatedly."""
    wanted = list(migrations) if migrations is not None else load_migrations()
    existed = db_path != ':memory:' and os.path.isfile(db_path) and os.path.getsize(db_path) > 0
    conn = connect(db_path)
    try:
        done = applied_versions(conn)
        _check_history(done, wanted)
        start = max(done, default=0)
        todo = [m for m in wanted if m.version not in done]
        if not todo:
            return MigrationReport(start, start, (), None)
        backup_path = _backup(conn, db_path, start, now) if (backup and existed) else None
        applied_names: list[str] = []
        for migration in todo:
            if _apply_one(conn, migration, now):
                applied_names.append(f'{migration.version:04d}_{migration.name}')
        return MigrationReport(start, max(m.version for m in wanted), tuple(applied_names), backup_path)
    finally:
        conn.close()


def status(db_path: str, migrations: Optional[Sequence[Migration]] = None) -> dict:
    """Read-only summary: does the database exist, what version is it, what is pending. Never writes."""
    wanted = list(migrations) if migrations is not None else load_migrations()
    latest = max((m.version for m in wanted), default=0)
    if db_path != ':memory:' and not os.path.isfile(db_path):
        return {
            'exists': False,
            'current': 0,
            'latest': latest,
            'pending': [f'{m.version:04d}_{m.name}' for m in wanted],
        }
    conn = connect(db_path, read_only=True)
    try:
        done = applied_versions(conn)
        _check_history(done, wanted)
        return {
            'exists': True,
            'current': max(done, default=0),
            'latest': latest,
            'pending': [f'{m.version:04d}_{m.name}' for m in wanted if m.version not in done],
        }
    finally:
        conn.close()
