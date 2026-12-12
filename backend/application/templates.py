"""Templates stored in the database: list, read, create/update, delete, preview, and import from template files.

* A template is validated by the strict template engine (`backend/domain`): `{{ name }}` placeholders only, no
  expressions. Its variables are re-detected and stored in `template_variables` on every save.
* The import reads `<name>.txt` + `<name>_subject.txt` pairs (the format the command line uses) and never changes the
  files. A template whose name already exists in the database is skipped, never overwritten.
* A template used by a campaign cannot be deleted, and cannot be edited while one of its campaigns is running.
"""

from __future__ import annotations

import os
import sqlite3
from typing import Any, Optional

from backend.application.db import now_iso
from backend.application.errors import Conflict, NotFound, ValidationFailed
from backend.domain.template import Template
from backend.domain.template_engine import TemplateSyntaxError

SAMPLE_MARKER = '[Your '   # same rule as the command line: sample text must be edited before a real send
MAX_NAME = 200


def _row(conn: sqlite3.Connection, template_id: int) -> sqlite3.Row:
    row = conn.execute('SELECT * FROM templates WHERE id=?', (template_id,)).fetchone()
    if row is None:
        raise NotFound(f'template {template_id} does not exist')
    return row


def _variables(conn: sqlite3.Connection, template_id: int) -> list[str]:
    return [r['variable_name'] for r in conn.execute(
        'SELECT variable_name FROM template_variables WHERE template_id=? ORDER BY id', (template_id,))]


def _public(conn: sqlite3.Connection, row: sqlite3.Row, *, full: bool) -> dict[str, Any]:
    used = conn.execute('SELECT COUNT(*) FROM campaigns WHERE template_id=?', (row['id'],)).fetchone()[0]
    out = {
        'id': row['id'], 'name': row['name'], 'description': row['description'] or '', 'subject': row['subject'],
        'variables': _variables(conn, row['id']), 'used_by': used, 'updated_at': row['updated_at'],
        'has_sample_text': SAMPLE_MARKER in row['subject'] or SAMPLE_MARKER in row['body'],
    }
    if full:
        out['body'] = row['body']
    return out


def list_templates(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute('SELECT * FROM templates ORDER BY name COLLATE NOCASE').fetchall()
    return [_public(conn, r, full=False) for r in rows]


def _escape_like(term: str) -> str:
    return term.replace('\\', '\\\\').replace('%', '\\%').replace('_', '\\_')


def list_templates_page(
    conn: sqlite3.Connection,
    *,
    limit: int = 50,
    cursor: Optional[int] = None,
    search: Optional[str] = None,
) -> dict[str, Any]:
    """Return one SQL-filtered, SQL-paginated page of templates: items, next_cursor, total."""
    page_size = max(1, min(int(limit), 200))
    offset = 0 if cursor is None else max(0, int(cursor))
    term = (search or '').strip()

    where_sql = ''
    params: tuple[Any, ...] = ()
    if term:
        pattern = f'%{_escape_like(term)}%'
        where_sql = (
            "WHERE name LIKE ? ESCAPE '\\' COLLATE NOCASE "
            "OR COALESCE(description, '') LIKE ? ESCAPE '\\' COLLATE NOCASE "
            "OR subject LIKE ? ESCAPE '\\' COLLATE NOCASE"
        )
        params = (pattern, pattern, pattern)

    total = conn.execute(f'SELECT COUNT(*) FROM templates {where_sql}', params).fetchone()[0]
    rows = conn.execute(
        f'SELECT * FROM templates {where_sql} ORDER BY name COLLATE NOCASE, id LIMIT ? OFFSET ?',
        (*params, page_size, offset),
    ).fetchall()
    items = [_public(conn, r, full=False) for r in rows]
    next_cursor = offset + len(items) if offset + len(items) < total else None
    return {'items': items, 'next_cursor': next_cursor, 'total': total}


def get_template(conn: sqlite3.Connection, template_id: int) -> dict[str, Any]:
    return _public(conn, _row(conn, template_id), full=True)


def validate(name: str, subject: str, body: str) -> Template:
    template = Template(name=name.strip(), subject=subject, body=body)
    problems = template.validate()
    if len(name) > MAX_NAME:
        problems.append(f'the name is longer than {MAX_NAME} characters')
    if problems:
        raise ValidationFailed('The template has problems: ' + '; '.join(problems), {'problems': problems})
    return template


def _running_campaign_uses(conn: sqlite3.Connection, template_id: int) -> bool:
    return conn.execute(
        "SELECT 1 FROM jobs j JOIN campaigns c ON c.id = j.campaign_id "
        "WHERE c.template_id=? AND j.status IN ('queued','running') LIMIT 1", (template_id,)).fetchone() is not None


def save_template(conn: sqlite3.Connection, data: dict[str, Any]) -> dict[str, Any]:
    """Create (no `id`) or update (with `id`) a template. Returns the stored template."""
    template = validate(data.get('name', ''), data.get('subject', ''), data.get('body', ''))
    description = (data.get('description') or '').strip()
    template_id: Optional[int] = data.get('id')
    stamp = now_iso()
    conn.execute('BEGIN IMMEDIATE')
    try:
        clash = conn.execute('SELECT id FROM templates WHERE name=? COLLATE NOCASE', (template.name,)).fetchone()
        if clash and clash['id'] != template_id:
            raise Conflict(f'a template named {template.name!r} already exists')
        if template_id is None:
            cur = conn.execute(
                'INSERT INTO templates(name, description, subject, body, content_format, signature, created_at, '
                "updated_at) VALUES(?,?,?,?,'text','',?,?)",
                (template.name, description, template.subject, template.body, stamp, stamp))
            template_id = cur.lastrowid
        else:
            _row(conn, template_id)
            if _running_campaign_uses(conn, template_id):
                raise Conflict('a campaign that uses this template is running; wait until it finishes')
            conn.execute('UPDATE templates SET name=?, description=?, subject=?, body=?, updated_at=? WHERE id=?',
                         (template.name, description, template.subject, template.body, stamp, template_id))
        _sync_variables(conn, template_id, template.detected_variables())
        conn.execute('COMMIT')
    except BaseException:
        conn.execute('ROLLBACK')
        raise
    return get_template(conn, template_id)


def _sync_variables(conn: sqlite3.Connection, template_id: int, names: list[str]) -> None:
    conn.execute('DELETE FROM template_variables WHERE template_id=?', (template_id,))
    conn.executemany('INSERT INTO template_variables(template_id, variable_name, required) VALUES(?,?,1)',
                     [(template_id, n) for n in names])


def delete_template(conn: sqlite3.Connection, template_id: int) -> dict[str, Any]:
    row = _row(conn, template_id)
    used = conn.execute('SELECT COUNT(*) FROM campaigns WHERE template_id=?', (template_id,)).fetchone()[0]
    if used:
        raise Conflict(f'template {row["name"]!r} is used by {used} campaign(s); delete or change them first')
    conn.execute('DELETE FROM templates WHERE id=?', (template_id,))
    return {'deleted': template_id}


def preview(data: dict[str, Any]) -> dict[str, Any]:
    """Render subject and body with the given sample values. Nothing is stored."""
    template = Template(name='preview', subject=data.get('subject', ''), body=data.get('body', ''))
    problems = template.validate()
    variables = template.detected_variables()
    if problems:
        return {'ok': False, 'problems': problems, 'variables': variables, 'missing': [], 'subject': None,
                'body': None}
    values = {k: v for k, v in (data.get('values') or {}).items() if isinstance(v, str)}
    try:
        message = template.render(values)
    except TemplateSyntaxError as exc:   # validate() already caught syntax; kept as a guard
        return {'ok': False, 'problems': [str(exc)], 'variables': variables, 'missing': [], 'subject': None,
                'body': None}
    return {'ok': message.ok, 'problems': [f'value for {n!r} is not allowed' for n in message.invalid],
            'variables': variables, 'missing': list(message.missing), 'subject': message.subject,
            'body': message.body}


def import_folder(conn: sqlite3.Connection, folder: str) -> dict[str, Any]:
    """Import `<name>.txt` + `<name>_subject.txt` pairs. Files are only read; existing names are skipped."""
    imported: list[str] = []
    skipped: list[dict[str, str]] = []
    if not os.path.isdir(folder):
        return {'folder': folder, 'imported': imported, 'skipped': skipped, 'found': 0}
    names = sorted(f[:-4] for f in os.listdir(folder)
                   if f.endswith('.txt') and not f.endswith('_subject.txt') and os.path.isfile(os.path.join(folder, f)))
    for name in names:
        subject_path = os.path.join(folder, f'{name}_subject.txt')
        if not os.path.isfile(subject_path):
            skipped.append({'name': name, 'reason': f'no {name}_subject.txt next to it'})
            continue
        if conn.execute('SELECT 1 FROM templates WHERE name=? COLLATE NOCASE', (name,)).fetchone():
            skipped.append({'name': name, 'reason': 'a template with this name already exists'})
            continue
        with open(os.path.join(folder, f'{name}.txt'), encoding='utf-8') as f:
            body = f.read()
        with open(subject_path, encoding='utf-8') as f:
            subject = f.read().strip('\r\n')   # the command line strips the subject file the same way
        try:
            save_template(conn, {'name': name, 'subject': subject, 'body': body,
                                 'description': f'Imported from {name}.txt'})
        except (ValidationFailed, Conflict) as exc:
            skipped.append({'name': name, 'reason': exc.message})
            continue
        imported.append(name)
    return {'folder': folder, 'imported': imported, 'skipped': skipped, 'found': len(names)}
