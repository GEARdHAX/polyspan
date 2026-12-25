"""Read-only desktop projections. Never serialize settings or diagnostic messages verbatim."""

from contextlib import closing
import os

try:  # Windows
    import msvcrt
except ImportError:  # pragma: no cover
    msvcrt = None
try:  # POSIX
    import fcntl
except ImportError:  # pragma: no cover
    fcntl = None

from backend.application.context import AppContext
from backend.application.db import open_db
from backend.application.setup import app_status


def _is_busy(lock_path: str) -> bool:
    """Return True if another job currently holds `lock_path`, without taking or creating it."""
    if not os.path.exists(lock_path):
        return False
    try:
        fd = os.open(lock_path, os.O_RDONLY)
    except OSError as exc:
        return not isinstance(exc, FileNotFoundError)
    try:
        os.lseek(fd, 0, os.SEEK_SET)
        if msvcrt is not None:
            try:
                os.read(fd, 1)
                return False
            except OSError:
                return True
        if fcntl is not None:
            try:
                fcntl.flock(fd, fcntl.LOCK_SH | fcntl.LOCK_NB)
            except OSError:
                return True
            try:
                fcntl.flock(fd, fcntl.LOCK_UN)
            except OSError:
                pass
            return False
        return False
    finally:
        os.close(fd)


def status(ctx: AppContext) -> dict:
    state = app_status(ctx)
    checks = []
    for check in state['checks']:
        message = check['message']
        if check['id'] == 'tracking' and not check['ok']:
            message = 'Check the tracking settings.'
        if check['id'] == 'database' and state['database']['error']:
            message = 'Check the database schema.'
        checks.append({'id': check['id'], 'ok': check['ok'], 'message': message})
    return {
        'ready': state['ready'],
        'busy': _is_busy(ctx.lock_path),
        'checks': checks,
        'env_file': ctx.env_file,
        'safety': {'dry_run': ctx.dry_run, 'sending_enabled': ctx.sending_enabled},
    }


def templates(ctx: AppContext, params: dict) -> dict:
    limit = params.get('limit', 50)
    offset = params.get('cursor') or 0
    search = params.get('search', '').strip()
    # Literal substring search: % and _ are ordinary characters.
    where = 'WHERE instr(lower(t.name), lower(?)) OR instr(lower(t.subject), lower(?))'
    with closing(open_db(ctx.db_path)) as conn:
        conn.execute('BEGIN')
        total = conn.execute(f'SELECT count(*) FROM templates t {where}', (search, search)).fetchone()[0]
        rows = conn.execute(
            f"""SELECT t.id, t.name, t.subject, t.updated_at,
                (SELECT count(*) FROM template_variables v WHERE v.template_id=t.id) AS variable_count
                FROM templates t {where} ORDER BY t.name COLLATE NOCASE, t.id LIMIT ? OFFSET ?""",
            (search, search, limit, offset),
        ).fetchall()
    end = offset + len(rows)
    return {'items': [dict(row) for row in rows], 'total': total, 'next_cursor': end if end < total else None}
