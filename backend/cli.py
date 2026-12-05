"""`python run.py db status|migrate [--apply]`: inspect or upgrade the database schema. Never sends email."""

from __future__ import annotations

import sys

from backend.infrastructure.database import MigrationError, migrate, status


def handle_db(sub: str | None, apply: bool, db_path: str) -> int:
    if sub not in ('status', 'migrate'):
        print('usage: run.py db {status|migrate} [--apply]')
        return 2
    try:
        info = status(db_path)
        if sub == 'status':
            if not info['exists']:
                print(f'no database yet at {db_path}; `db migrate --apply` would create it at version {info["latest"]}')
            else:
                print(
                    f'database {db_path}: version {info["current"]} of {info["latest"]}; '
                    f'pending: {", ".join(info["pending"]) or "none"}'
                )
            return 0
        if not info['pending']:
            print(f'database is up to date (version {info["current"]}); nothing to do')
            return 0
        print(f'pending migrations: {", ".join(info["pending"])}')
        if not apply:
            print('[preview only - add --apply to migrate; an existing database is backed up first]')
            return 0
        report = migrate(db_path)
        if report.backup_path:
            print(f'backup written: {report.backup_path}')
        print(f'migrated version {report.from_version} -> {report.to_version}: {", ".join(report.applied)}')
        return 0
    except MigrationError as exc:
        print(f'NOT MIGRATED: {exc}', file=sys.stderr)
        return 1
