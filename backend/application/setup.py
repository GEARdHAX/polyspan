"""Start-up and configuration: status checks, database preparation, Google client import, sign-in, sheet inspection
and the explicit import of an existing installation.

Nothing here changes the safety locks (`DRY_RUN`, `ENABLE_EMAIL_SENDING`): they are only reported. An existing
installation's `.env` is never copied by the import, so the user stays the only one who can open the locks.
"""

from __future__ import annotations

import os
import shutil
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Optional

from backend.application.context import AppContext
from backend.application.errors import AppError, Busy, NotFound, ValidationFailed
from backend.infrastructure.database import MigrationError, migrate, status as schema_status

LOCK_WAIT_SECONDS = 5


def _stamp() -> str:
    return datetime.now().strftime('%Y%m%d-%H%M%S')


def database_state(ctx: AppContext) -> dict[str, Any]:
    try:
        info = schema_status(ctx.db_path)
    except MigrationError as exc:
        return {'path': ctx.db_path, 'exists': True, 'ready': False, 'current': None, 'latest': None,
                'pending': [], 'error': str(exc)}
    return {'path': ctx.db_path, 'exists': info['exists'], 'ready': info['exists'] and not info['pending'],
            'current': info['current'], 'latest': info['latest'], 'pending': info['pending'], 'error': None}


def template_files(folder: str) -> int:
    if not os.path.isdir(folder):
        return 0
    return sum(1 for f in os.listdir(folder)
               if f.endswith('.txt') and not f.endswith('_subject.txt')
               and os.path.isfile(os.path.join(folder, f[:-4] + '_subject.txt')))


def app_status(ctx: AppContext) -> dict[str, Any]:
    """Everything the start screen needs. Reads only; never returns a secret or a setting's value."""
    from backend.integrations.google import client_configured, sign_in_state

    db = database_state(ctx)
    client = {'ok': True, 'reason': None} if ctx.demo else client_configured(ctx)
    auth = sign_in_state(ctx)
    try:
        tracking = {'enabled': ctx.tracking().enabled, 'error': None}
    except ValueError as exc:
        tracking = {'enabled': None, 'error': str(exc)}
    checks = [
        {'id': 'database', 'ok': db['ready'],
         'message': 'Database ready' if db['ready'] else (
             db['error'] or ('No database yet' if not db['exists'] else 'The database needs an upgrade'))},
        {'id': 'google_client', 'ok': client['ok'],
         'message': ('Google OAuth client found' if client['ok']
                     else 'Import your Google OAuth client (credentials.json)')},
        {'id': 'google_sign_in', 'ok': auth['signed_in'] and auth['scopes_ok'],
         'message': 'Signed in to Google' if auth['signed_in'] and auth['scopes_ok'] else (
             'Sign in again: a permission is missing' if auth['signed_in'] else 'Not signed in to Google')},
        {'id': 'tracking', 'ok': tracking['error'] is None,
         'message': tracking['error'] or ('Open/click tracking is ON' if tracking['enabled'] else 'Tracking is off')},
    ]
    return {
        'home': ctx.home, 'env_file': ctx.env_file, 'env_file_exists': os.path.isfile(ctx.env_file),
        'demo': ctx.demo,
        'safety': {'dry_run': ctx.dry_run, 'sending_enabled': ctx.sending_enabled, 'locks_open': ctx.locks_open},
        'tracking': tracking, 'database': db,
        'google': {'client_ok': client['ok'], 'client_problem': client['reason'], **auth},
        'templates_dir': {'path': ctx.templates_dir, 'importable': template_files(ctx.templates_dir)},
        'checks': checks,
        'ready': all(c['ok'] for c in checks[:3]),
    }


def _run_lock(ctx: AppContext):
    from services.run_lock import RunLock

    lock = RunLock(ctx.lock_path)
    if not lock.acquire(LOCK_WAIT_SECONDS):
        raise Busy('Another Polyspan job is running (perhaps the scheduled refresh). Try again in a minute.')
    return lock


def prepare_database(ctx: AppContext, *, acquire_lock: bool = True) -> dict[str, Any]:
    """Create the database, or upgrade it (an existing database is backed up first)."""
    lock = _run_lock(ctx) if acquire_lock else None
    try:
        report = migrate(ctx.db_path)
    except MigrationError as exc:
        raise AppError(f'The database was not changed: {exc}') from exc
    finally:
        if lock is not None:
            lock.release()
    return {'from_version': report.from_version, 'to_version': report.to_version, 'applied': list(report.applied),
            'backup_path': report.backup_path}


def _backup_path(dest: str) -> str:
    candidate = f'{dest}.bak-{_stamp()}'
    n = 1
    while os.path.exists(candidate):
        n += 1
        candidate = f'{dest}.bak-{_stamp()}-{n}'
    return candidate


def import_client(ctx: AppContext, source: str) -> dict[str, Any]:
    """Copy a Google OAuth client file into the home. A different existing file is kept as a backup, never lost."""
    from backend.integrations.google import MAX_CLIENT_FILE_BYTES, check_client_json

    if not os.path.isfile(source):
        raise NotFound('That file does not exist.')
    if os.path.getsize(source) > MAX_CLIENT_FILE_BYTES:
        raise ValidationFailed('That file is too large to be a Google OAuth client file.')
    try:
        with open(source, encoding='utf-8') as f:
            text = f.read()
    except UnicodeDecodeError as exc:
        raise ValidationFailed('This is not a usable OAuth client file: the file is not valid UTF-8 text.') from exc
    problems = check_client_json(text)
    if problems:
        raise ValidationFailed('This is not a usable OAuth client file: ' + problems[0], {'problems': problems})
    dest = ctx.credentials_file
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    backup = None
    if os.path.isfile(dest):
        with open(dest, encoding='utf-8') as f:
            if f.read() == text:
                return {'imported': True, 'unchanged': True, 'backup_path': None}
        backup = _backup_path(dest)
        os.replace(dest, backup)
    tmp = dest + '.tmp'
    try:
        with open(tmp, 'w', encoding='utf-8') as f:
            f.write(text)
        os.replace(tmp, dest)
    except BaseException:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass
        raise
    return {'imported': True, 'unchanged': False, 'backup_path': backup}


def sign_in(ctx: AppContext) -> dict[str, Any]:
    """Interactive Google sign-in in the system browser (the existing installed-app flow)."""
    from backend.integrations.google import clients, sign_in_state

    clients(ctx, interactive=True)
    return sign_in_state(ctx)


def inspect_sheet(ctx: AppContext, conn: Optional[sqlite3.Connection], url: str, worksheet: Optional[str],
                  template_id: Optional[int]) -> dict[str, Any]:
    """Worksheets of a spreadsheet; with `worksheet`, its headers and suggested column mapping."""
    from backend.application import campaigns
    from backend.integrations.google import clients

    sheet_id = campaigns.spreadsheet_id(url)
    _gmail, sheets = clients(ctx, interactive=False)
    try:
        tabs = sheets.list_tabs(sheet_id)
    except Exception as exc:   # HttpError 404/403 and friends: say it plainly
        raise ValidationFailed(f'Could not open that spreadsheet ({type(exc).__name__}). Check the address and that '
                               'the signed-in Google account can open it.') from exc
    out: dict[str, Any] = {'spreadsheet_id': sheet_id, 'tabs': tabs, 'worksheet': None}
    if not worksheet:
        return out
    if worksheet not in tabs:
        raise ValidationFailed(f'There is no worksheet named {worksheet!r} in that spreadsheet.')
    values = sheets.get_tab_values(sheet_id, worksheet)
    headers = [str(h) for h in (values[0] if values else [])]
    rows = sum(1 for r in values[1:] if any(str(x).strip() for x in r))
    variables: list[str] = []
    if template_id and conn is not None:
        variables = [r['variable_name'] for r in conn.execute(
            'SELECT variable_name FROM template_variables WHERE template_id=? ORDER BY id', (template_id,))]
    out.update(worksheet=worksheet, headers=headers, rows=rows,
               email_column=campaigns.guess_email_column(headers),
               has_status_column=campaigns.DEFAULT_STATUS_COLUMN.casefold().replace(' ', '') in
               {h.casefold().replace(' ', '').replace('_', '') for h in headers},
               mapping=campaigns.auto_map(variables, headers))
    return out


# -- explicit import of an existing installation -----------------------------------------------------------------------
FILES = ('credentials.json', 'tab_mapping.json', os.path.join('logs', 'tracking.json'))


def _db_is_empty(path: str) -> bool:
    conn = sqlite3.connect(f'file:{path}?mode=ro', uri=True)
    try:
        for table in ('messages', 'templates', 'campaigns'):
            if conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)).fetchone():
                if conn.execute(f'SELECT COUNT(*) FROM {table}').fetchone()[0]:   # noqa: S608 - fixed table names
                    return False
        return True
    finally:
        conn.close()


def import_installation(ctx: AppContext, source: str, progress: Callable[[dict], None] = lambda _: None,
                        *, acquire_lock: bool = True) -> dict[str, Any]:
    """Copy an existing Polyspan folder's data into the home. Never deletes or changes anything in `source`, never
    overwrites a file in the home (an EMPTY database made by "Prepare database" is set aside, not deleted), and never
    copies `.env`."""
    source = os.path.abspath(source)
    if not os.path.isdir(source):
        raise NotFound('That folder does not exist.')
    if os.path.normcase(source) == os.path.normcase(os.path.abspath(ctx.home)):
        raise ValidationFailed('That folder is already the Polyspan home.')
    copied: list[str] = []
    skipped: list[dict[str, str]] = []
    notes: list[str] = []
    lock = _run_lock(ctx) if acquire_lock else None
    try:
        progress({'stage': 'copying files'})
        if os.path.isfile(os.path.join(source, 'token.json')):
            skipped.append({'item': 'token.json', 'reason': 'Sign in again to use Windows Credential Manager.'})
            notes.append('Legacy token.json left untouched. Remove it manually after verifying the new sign-in.')
        for rel in FILES:
            _copy_file(os.path.join(source, rel), ctx.path(rel), rel, copied, skipped)
        for folder, suffix in (('templates', '.txt'), ('assets', '.pdf')):
            src_dir = os.path.join(source, folder)
            if os.path.isdir(src_dir):
                for name in sorted(os.listdir(src_dir)):
                    if name.endswith(suffix) and os.path.isfile(os.path.join(src_dir, name)):
                        rel = os.path.join(folder, name)
                        _copy_file(os.path.join(src_dir, name), ctx.path(rel), rel, copied, skipped)
        progress({'stage': 'copying the database'})
        src_db = os.path.join(source, 'data', 'tracking.db')
        staged_db: Optional[str] = None
        if os.path.isfile(src_db):
            dest_db = ctx.db_path
            if os.path.isfile(dest_db) and not _db_is_empty(dest_db):
                skipped.append({'item': 'data/tracking.db', 'reason': 'the home already has a database with data'})
            else:
                os.makedirs(os.path.dirname(dest_db), exist_ok=True)
                staged_db = f'{dest_db}.importing-{_stamp()}-{os.getpid()}'
                src_uri = Path(src_db).resolve().as_uri() + '?mode=ro'
                if not os.path.exists(src_db + '-wal'):
                    src_uri += '&immutable=1'
                try:
                    src = sqlite3.connect(src_uri, uri=True)
                    dst = sqlite3.connect(staged_db)
                    try:
                        src.backup(dst)   # consistent copy even if the old installation is running
                    finally:
                        dst.close()
                        src.close()
                except BaseException:
                    for sidecar in ('', '-wal', '-shm'):
                        if os.path.exists(staged_db + sidecar):
                            try:
                                os.remove(staged_db + sidecar)
                            except OSError:
                                pass
                    raise
                copied.append('data/tracking.db')
        if os.path.isfile(os.path.join(source, '.env')):
            notes.append('Your .env file was NOT copied: the safety switches and other settings are yours to set. '
                         f'Copy the lines you need into {ctx.env_file} yourself.')
        if staged_db is not None:
            # Upgrade the staged copy BEFORE replacing dest_db so concurrent callers (such as jobs.get
            # polling this worker) never observe an un-migrated database at ctx.db_path.
            progress({'stage': 'upgrading the copied database'})
            try:
                report = migrate(staged_db)
            except MigrationError as exc:
                for sidecar in ('', '-wal', '-shm'):
                    if os.path.exists(staged_db + sidecar):
                        try:
                            os.remove(staged_db + sidecar)
                        except OSError:
                            pass
                raise AppError(f'The database was not changed: {exc}') from exc
            dest_db = ctx.db_path
            if os.path.isfile(dest_db):
                aside = f'{dest_db}.empty-before-import-{_stamp()}'
                os.replace(dest_db, aside)
                notes.append(f'The empty database that was there was kept as {os.path.basename(aside)}.')
            for sidecar in ('-wal', '-shm'):
                if os.path.exists(dest_db + sidecar):
                    try:
                        os.remove(dest_db + sidecar)
                    except OSError:
                        pass
            os.replace(staged_db, dest_db)
            for sidecar in ('-wal', '-shm'):
                if os.path.exists(staged_db + sidecar):
                    os.replace(staged_db + sidecar, dest_db + sidecar)
            if report.backup_path:
                notes.append(f'The copied database was upgraded; its pre-upgrade copy is {report.backup_path}.')
    finally:
        if lock is not None:
            lock.release()
    notes.append('Nothing in the original folder was changed or deleted. Use only ONE folder from now on: set '
                 f'POLYSPAN_HOME={ctx.home} for the command line and scheduled tasks too.')
    return {'source': source, 'home': ctx.home, 'copied': copied, 'skipped': skipped, 'notes': notes}


def _copy_file(src: str, dest: str, label: str, copied: list, skipped: list) -> None:
    if not os.path.isfile(src):
        return
    label = label.replace(os.sep, '/')
    if os.path.exists(dest):
        skipped.append({'item': label, 'reason': 'already exists in the home'})
        return
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    shutil.copy2(src, dest)
    copied.append(label)
