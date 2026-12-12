"""Read-only desktop projections. Never serialize settings or diagnostic messages verbatim."""

from contextlib import closing

from backend.application.context import AppContext
from backend.application.db import open_db
from backend.application.setup import app_status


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
            f"""SELECT t.name, t.subject, t.updated_at,
                (SELECT count(*) FROM template_variables v WHERE v.template_id=t.id) AS variable_count
                FROM templates t {where} ORDER BY t.name COLLATE NOCASE, t.id LIMIT ? OFFSET ?""",
            (search, search, limit, offset),
        ).fetchall()
    end = offset + len(rows)
    return {'items': [dict(row) for row in rows], 'total': total, 'next_cursor': end if end < total else None}
