"""Campaigns: one Google worksheet + one template + a column mapping, run by the EXISTING sending engine.

A campaign is turned into exactly the configuration the command line uses (`tab_mapping.json` format, one tab) and a
template object with the same interface as `EmailTemplateService`. `OutreachService` then runs unchanged, so every
safety rule applies as before:

* duplicate-send keys stay `<worksheet name>|<email>`, so anyone already emailed from a tab with that name (by the
  command line or by another campaign) is never emailed again from it;
* the sheet's `Merge status` column decides first, then the tracking database (reservation, `uncertain` never
  retried, suppression of addresses that replied or bounced anywhere).
"""

from __future__ import annotations

import re
import sqlite3
from typing import Any, Optional

from backend.application.db import dumps, loads, now_iso
from backend.application.errors import Conflict, NotFound, ValidationFailed
from backend.application.templates import SAMPLE_MARKER
from services.email_template_service import EmailTemplateService

CAMPAIGN_TYPES = ('recruiter', 'founder', 'cold', 'followup', 'other')
DEFAULT_STATUS_COLUMN = 'Merge status'
DEFAULT_SEND_LIMIT = 50
MAX_SEND_LIMIT = 500
SHEET_URL_RE = re.compile(r'^https://docs\.google\.com/spreadsheets/d/([A-Za-z0-9_-]{20,})(?:[/?#].*)?$')
SHEET_ID_RE = re.compile(r'^[A-Za-z0-9_-]{20,}$')


def spreadsheet_id(url: str) -> str:
    """The spreadsheet id from a Google Sheets URL (or a bare id). Raises ValidationFailed otherwise."""
    text = (url or '').strip()
    m = SHEET_URL_RE.match(text)
    if m:
        return m.group(1)
    if SHEET_ID_RE.match(text):
        return text
    raise ValidationFailed('Paste the address of a Google spreadsheet, like '
                           'https://docs.google.com/spreadsheets/d/…/edit')


def _norm(s: str) -> str:
    return re.sub(r'[\s_]+', '', str(s)).casefold()   # same rule as OutreachService (case, spaces, underscores)


def auto_map(variables: list[str], headers: list[str]) -> dict[str, Optional[str]]:
    """{variable: header or None}: a header matches when equal after ignoring case, spaces and underscores."""
    by_norm: dict[str, str] = {}
    for h in headers:
        by_norm.setdefault(_norm(h), h)
    return {v: by_norm.get(_norm(v)) for v in variables}


def guess_email_column(headers: list[str]) -> Optional[str]:
    for h in headers:
        if 'email' in _norm(h) or 'e-mail' in str(h).casefold():
            return h
    return None


# -- persistence ------------------------------------------------------------------------------------------------------
def _row(conn: sqlite3.Connection, campaign_id: int) -> sqlite3.Row:
    row = conn.execute(
        'SELECT c.*, t.name AS template_name, t.updated_at AS template_updated_at, '
        'ds.configuration_reference AS spreadsheet_id, r.resource_name AS worksheet '
        'FROM campaigns c JOIN templates t ON t.id = c.template_id '
        'LEFT JOIN data_sources ds ON ds.id = c.datasource_id '
        'LEFT JOIN data_source_resources r ON r.id = c.resource_id WHERE c.id=?', (campaign_id,)).fetchone()
    if row is None:
        raise NotFound(f'campaign {campaign_id} does not exist')
    return row


def _public(conn: sqlite3.Connection, row: sqlite3.Row) -> dict[str, Any]:
    cfg = loads(row['configuration'], {})
    mappings = {r['variable_name']: r['source_column'] for r in conn.execute(
        'SELECT variable_name, source_column FROM column_mappings WHERE campaign_id=? ORDER BY id', (row['id'],))}
    last = conn.execute(
        'SELECT id, kind, status, finished_at FROM jobs '
        "WHERE campaign_id=? AND kind IN ('campaign.plan','campaign.send') "
        'ORDER BY id DESC LIMIT 1', (row['id'],)).fetchone()
    sent = conn.execute(
        "SELECT COUNT(*) FROM send_log WHERE campaign_id=? AND status='sent'",
        (row['id'],)).fetchone()[0]
    return {
        'id': row['id'], 'name': row['name'], 'description': row['description'] or '',
        'campaign_type': cfg.get('campaign_type', 'other'),
        'template_id': row['template_id'], 'template_name': row['template_name'],
        'sheet_url': cfg.get('sheet_url', ''), 'spreadsheet_id': row['spreadsheet_id'], 'worksheet': row['worksheet'],
        'email_column': cfg.get('email_column', ''), 'status_column': cfg.get('status_column', DEFAULT_STATUS_COLUMN),
        'attach_resume': bool(cfg.get('attach_resume', False)),
        'send_limit': int(cfg.get('send_limit', DEFAULT_SEND_LIMIT)),
        'mappings': mappings, 'status': row['status'], 'updated_at': row['updated_at'],
        'sent_count': sent,
        'last_job': dict(last) if last else None,
    }


def list_campaigns(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    ids = [r['id'] for r in conn.execute('SELECT id FROM campaigns ORDER BY updated_at DESC, id DESC')]
    return [_public(conn, _row(conn, i)) for i in ids]


def get_campaign(conn: sqlite3.Connection, campaign_id: int) -> dict[str, Any]:
    return _public(conn, _row(conn, campaign_id))


def is_running(conn: sqlite3.Connection, campaign_id: int) -> bool:
    return conn.execute("SELECT 1 FROM jobs WHERE campaign_id=? AND status IN ('queued','running') LIMIT 1",
                        (campaign_id,)).fetchone() is not None


def _clean(data: dict[str, Any], conn: sqlite3.Connection) -> dict[str, Any]:
    problems: list[str] = []
    name = (data.get('name') or '').strip()
    if not name:
        problems.append('the campaign needs a name')
    elif len(name) > 200:
        problems.append('the name is longer than 200 characters')
    ctype = data.get('campaign_type') or 'other'
    if ctype not in CAMPAIGN_TYPES:
        problems.append(f'campaign type must be one of {", ".join(CAMPAIGN_TYPES)}')
    template = conn.execute('SELECT id FROM templates WHERE id=?', (data.get('template_id'),)).fetchone()
    if template is None:
        problems.append('choose a template')
    sheet_url = (data.get('sheet_url') or '').strip()
    sheet_id = None
    try:
        sheet_id = spreadsheet_id(sheet_url)
    except ValidationFailed as exc:
        problems.append(exc.message)
    worksheet = (data.get('worksheet') or '').strip()
    if not worksheet:
        problems.append('choose the worksheet (tab) that holds the contacts')
    email_column = (data.get('email_column') or '').strip()
    if not email_column:
        problems.append('choose the column that holds the email address')
    status_column = (data.get('status_column') or DEFAULT_STATUS_COLUMN).strip()
    try:
        send_limit = int(data.get('send_limit') or DEFAULT_SEND_LIMIT)
    except (TypeError, ValueError):
        send_limit = 0
    if not 1 <= send_limit <= MAX_SEND_LIMIT:
        problems.append(f'the send limit must be between 1 and {MAX_SEND_LIMIT}')
    mappings = {}
    for var, column in (data.get('mappings') or {}).items():
        column = (column or '').strip()
        if column:
            mappings[var] = column
    if _norm(status_column) == _norm(email_column) and email_column:
        problems.append('the status column must be different from the email column')
    if problems:
        raise ValidationFailed('The campaign has problems: ' + '; '.join(problems), {'problems': problems})
    return {'name': name, 'description': (data.get('description') or '').strip(), 'campaign_type': ctype,
            'template_id': template['id'], 'sheet_url': sheet_url, 'spreadsheet_id': sheet_id,
            'worksheet': worksheet, 'email_column': email_column, 'status_column': status_column,
            'attach_resume': bool(data.get('attach_resume')), 'send_limit': send_limit, 'mappings': mappings}


def _data_source(conn: sqlite3.Connection, sheet_id: str, worksheet: str, stamp: str) -> tuple[int, int]:
    row = conn.execute("SELECT id FROM data_sources WHERE provider_type='google_sheets' AND configuration_reference=?",
                       (sheet_id,)).fetchone()
    if row:
        ds_id = row['id']
    else:
        ds_id = conn.execute(
            "INSERT INTO data_sources(name, provider_type, configuration_reference, connection_status, created_at, "
            "updated_at) VALUES(?, 'google_sheets', ?, 'unknown', ?, ?)",
            (f'Google spreadsheet {sheet_id}', sheet_id, stamp, stamp)).lastrowid
    res = conn.execute('SELECT id FROM data_source_resources WHERE datasource_id=? AND external_resource_id=?',
                       (ds_id, worksheet)).fetchone()
    if res:
        return ds_id, res['id']
    res_id = conn.execute(
        "INSERT INTO data_source_resources(datasource_id, external_resource_id, resource_name, resource_type) "
        "VALUES(?,?,?,'worksheet')", (ds_id, worksheet, worksheet)).lastrowid
    return ds_id, res_id


def save_campaign(conn: sqlite3.Connection, data: dict[str, Any]) -> dict[str, Any]:
    clean = _clean(data, conn)
    campaign_id: Optional[int] = data.get('id')
    stamp = now_iso()
    config = {k: clean[k] for k in ('campaign_type', 'sheet_url', 'email_column', 'status_column', 'attach_resume',
                                    'send_limit')}
    conn.execute('BEGIN IMMEDIATE')
    try:
        clash = conn.execute('SELECT id FROM campaigns WHERE name=? COLLATE NOCASE', (clean['name'],)).fetchone()
        if clash and clash['id'] != campaign_id:
            raise Conflict(f'a campaign named {clean["name"]!r} already exists')
        ds_id, res_id = _data_source(conn, clean['spreadsheet_id'], clean['worksheet'], stamp)
        if campaign_id is None:
            campaign_id = conn.execute(
                "INSERT INTO campaigns(name, description, datasource_id, resource_id, template_id, status, "
                "configuration, legacy_key_format, created_at, updated_at) VALUES(?,?,?,?,?,'ready',?,'tab|email',?,?)",
                (clean['name'], clean['description'], ds_id, res_id, clean['template_id'], dumps(config), stamp,
                 stamp)).lastrowid
        else:
            _row(conn, campaign_id)
            if is_running(conn, campaign_id):
                raise Conflict('this campaign is running; wait until it finishes before changing it')
            conn.execute(
                'UPDATE campaigns SET name=?, description=?, datasource_id=?, resource_id=?, template_id=?, '
                'configuration=?, updated_at=? WHERE id=?',
                (clean['name'], clean['description'], ds_id, res_id, clean['template_id'], dumps(config), stamp,
                 campaign_id))
        conn.execute('DELETE FROM column_mappings WHERE campaign_id=?', (campaign_id,))
        conn.executemany('INSERT INTO column_mappings(campaign_id, variable_name, source_column) VALUES(?,?,?)',
                         [(campaign_id, v, c) for v, c in clean['mappings'].items()])
        conn.execute('COMMIT')
    except BaseException:
        conn.execute('ROLLBACK')
        raise
    return get_campaign(conn, campaign_id)


def delete_campaign(conn: sqlite3.Connection, campaign_id: int) -> dict[str, Any]:
    row = _row(conn, campaign_id)
    if is_running(conn, campaign_id):
        raise Conflict('this campaign is running')
    history = conn.execute('SELECT COUNT(*) FROM send_log WHERE campaign_id=?', (campaign_id,)).fetchone()[0]
    linked = conn.execute('SELECT COUNT(*) FROM messages WHERE campaign_id=?', (campaign_id,)).fetchone()[0]
    if history or linked:
        raise Conflict(f'campaign {row["name"]!r} has sending history, which is kept; it cannot be deleted')
    conn.execute('BEGIN IMMEDIATE')
    try:
        conn.execute('UPDATE jobs SET campaign_id=NULL WHERE campaign_id=?', (campaign_id,))
        conn.execute('DELETE FROM campaign_recipients WHERE campaign_id=?', (campaign_id,))
        conn.execute('DELETE FROM campaigns WHERE id=?', (campaign_id,))
        conn.execute('COMMIT')
    except BaseException:
        conn.execute('ROLLBACK')
        raise
    return {'deleted': campaign_id}


# -- bridge to the existing sending engine ---------------------------------------------------------------------------
class CampaignTemplates(EmailTemplateService):
    """`EmailTemplateService` whose two files (`<key>.txt`, `<key>_subject.txt`) come from the database."""

    def __init__(self, key: str, subject: str, body: str):
        super().__init__(templates_dir='(database)')
        self._files = {f'{key}.txt': body, f'{key}_subject.txt': subject}

    def load_template(self, name, kind='html'):
        try:
            return self._files[f'{name}.{kind}']
        except KeyError:
            raise FileNotFoundError(f'template {name}.{kind} is not part of this campaign') from None

    def find_unedited(self):
        return sorted(n for n, text in self._files.items() if SAMPLE_MARKER in text)


def engine_config(conn: sqlite3.Connection, campaign_id: int) -> dict[str, Any]:
    """Everything needed to build an OutreachService for this campaign, plus a version stamp for plan tokens."""
    c = get_campaign(conn, campaign_id)
    t = conn.execute('SELECT subject, body, updated_at FROM templates WHERE id=?', (c['template_id'],)).fetchone()
    key = f'campaign-{campaign_id}'
    cfg = {
        'header_row': 1,
        'merge_status_header': c['status_column'],
        'sent_value': 'EMAIL_SENT',
        'tabs': {c['worksheet']: {
            'template': key, 'email_header': c['email_column'], 'attach_resume': c['attach_resume'],
            'field_map': dict(c['mappings']), 'campaign': c['name'],
        }},
    }
    return {
        'campaign': c, 'cfg': cfg, 'templates': CampaignTemplates(key, t['subject'], t['body']),
        'version': f"{c['updated_at']}|{t['updated_at']}",
    }
