"""CLI reports from the tracking store.

Honesty rules baked in:
- Opens/clicks are counted only for messages that were actually sent with tracking; messages
  sent without the pixel/links are reported as "untracked", never as "not opened".
- "Delivered" is shown only as *confirmed by evidence* (a real open, click or reply). No bounce
  seen does NOT mean delivered, so the remainder is reported as "unconfirmed".
- Bounce/reply numbers (and their rates) are shown as n/a until the matching ingest has run.
- Opens are reported both raw (every fetch that passed de-duplication) and "real" (excluding
  fetches that look like scanners or arrive implausibly soon after sending).
"""
from datetime import date, datetime, timezone


def _bound(day, end=False):
    if not day:
        return None
    d = date.fromisoformat(day)
    return datetime(d.year, d.month, d.day, tzinfo=timezone.utc).isoformat()


def _group_key(row, by):
    if by == 'campaign':
        return row['campaign'] or '(none)'
    if by == 'tab':
        return row['tab'] or '(none)'
    if by == 'recipient':
        return row['recipient']
    if by == 'day':
        return (row['sent_at'] or 'undated')[:10]
    return 'ALL'


def _rate(num, den):
    return None if not den else num / den


def _summarise(rows, ingested):
    tracked = [r for r in rows if r['tracking_enabled']]
    linked = [r for r in tracked if r['link_count']]
    opened = [r for r in tracked if r['opens_real']]
    clicked = [r for r in linked if r['clicks_real']]
    replied = [r for r in rows if r['replies']]
    perm = [r for r in rows if r['bounces_perm']]
    temp = [r for r in rows if r['bounces_temp'] and not r['bounces_perm']]
    confirmed = [r for r in rows if r['opens_real'] or r['clicks_real'] or r['replies']]
    unconfirmed = [r for r in rows if not (r['opens_real'] or r['clicks_real'] or r['replies'] or r['bounces_perm'])]
    return {
        'sent': len(rows),
        'untracked': len(rows) - len(tracked),
        'delivered_confirmed': len(confirmed),
        'delivered_unconfirmed': len(unconfirmed),
        'opens_raw': sum(r['opens_total'] for r in tracked),
        'opens_real': sum(r['opens_real'] for r in tracked),
        'unique_opens': len(opened),
        'clicks_raw': sum(r['clicks_total'] for r in linked),
        'clicks_real': sum(r['clicks_real'] for r in linked),
        'unique_clicks': len(clicked),
        'bounced': len(perm),
        'bounce_temporary': len(temp),
        'replies': len(replied),
        'open_rate': _rate(len(opened), len(tracked)),
        'click_rate': _rate(len(clicked), len(linked)),
        'bounce_rate': _rate(len(perm), len(rows)) if ingested['bounce'] else None,
        'reply_rate': _rate(len(replied), len(rows)) if ingested['reply'] else None,
        'tracked': len(tracked),
    }


def build_report(store, by=None, campaign=None, tab=None, recipient=None, since=None, until=None):
    rows = store.message_rows(state='sent', campaign=campaign, tab=tab, recipient=recipient,
                              since=_bound(since), until=_bound(until))
    ingested = {'bounce': bool(store.meta_get('last_bounce_ingest')),
                'reply': bool(store.meta_get('last_reply_ingest'))}
    groups = {}
    for r in rows:
        groups.setdefault(_group_key(r, by), []).append(r)
    table = [dict(group=k, **_summarise(v, ingested)) for k, v in sorted(groups.items())]
    if by:  # always add a total row for grouped output
        table.append(dict(group='TOTAL', **_summarise(rows, ingested)))
    notes = []
    if not ingested['bounce']:
        notes.append('bounces: not ingested yet (run `track ingest --apply`); bounce rate is n/a')
    if not ingested['reply']:
        notes.append('replies: not ingested yet (run `track ingest --apply`); reply rate is n/a')
    undated = sum(1 for r in rows if not r['sent_at'])
    if undated:
        notes.append(f'{undated} message(s) have no send timestamp (sent before tracking existed)')
    if (since or until) and any(not r['sent_at'] for r in store.message_rows(state='sent')):
        notes.append('date filters exclude messages sent before tracking existed (no timestamp)')
    uncertain = len(store.uncertain_messages())
    if uncertain:
        notes.append(f'{uncertain} message(s) are in an uncertain send state: run `track uncertain`')
    if rows and not any(r['tracking_enabled'] for r in rows):
        notes.append('no message in this selection was sent with tracking: open/click metrics are n/a')
    return table, notes


def _fmt_rate(value, denominator_note=False):
    return 'n/a' if value is None else f"{value * 100:.1f}%"


def _csv_safe(text):
    """Stop spreadsheet programs from running a text cell as a formula."""
    if text.startswith(('=', '+', '-', '@')):
        return "'" + text
    return text


_COLUMNS = [
    ('group', 'GROUP', 28), ('sent', 'SENT', 5), ('delivered_confirmed', 'DELIV*', 6),
    ('delivered_unconfirmed', 'UNCONF', 6), ('unique_opens', 'U.OPEN', 6), ('opens_real', 'OPENS', 5),
    ('unique_clicks', 'U.CLK', 5), ('clicks_real', 'CLICKS', 6), ('bounced', 'BOUNCE', 6),
    ('bounce_temporary', 'TEMP', 4), ('replies', 'REPLY', 5), ('open_rate', 'OPEN%', 6),
    ('click_rate', 'CLICK%', 6), ('bounce_rate', 'BNC%', 6), ('reply_rate', 'RPL%', 6),
]


def to_csv_rows(table):
    """Return the report as CSV rows: a header, then one row per group. Cells shown as n/a are left empty."""
    rows = [[header for _, header, _ in _COLUMNS]]
    for row in table:
        cells = []
        for key, _, _ in _COLUMNS:
            value = row[key]
            if key == 'group':
                value = _csv_safe(value)
            elif key.endswith('_rate'):
                value = '' if value is None else _fmt_rate(value)
            elif key in ('unique_opens', 'opens_real', 'unique_clicks', 'clicks_real') and row['tracked'] == 0:
                value = ''
            cells.append(value)
        rows.append(cells)
    return rows


def format_report(table, notes):
    if not table:
        return 'No sent messages match.\n' + ''.join(f'  note: {n}\n' for n in notes)
    lines = [' '.join(h.ljust(w) for _, h, w in _COLUMNS)]
    for row in table:
        cells = []
        for key, _, w in _COLUMNS:
            v = row[key]
            if key.endswith('_rate'):
                v = _fmt_rate(v)
            elif key in ('unique_opens', 'opens_real') and row['tracked'] == 0:
                v = 'n/a'
            elif key in ('unique_clicks', 'clicks_real') and row['tracked'] == 0:
                v = 'n/a'
            cells.append(str(v)[:w].ljust(w))
        lines.append(' '.join(cells))
    lines.append('')
    lines.append('* DELIV = delivered, confirmed only by a real open, click or reply. UNCONF = no evidence either way')
    lines.append('  (a missing bounce notice is not proof of delivery). OPENS/CLICKS exclude scanner-like and too-fast')
    lines.append('  fetches and cover tracked messages only. Rates use tracked (open/click) or all sent (bounce/reply).')
    lines += [f'  note: {n}' for n in notes]
    return '\n'.join(lines) + '\n'


def _to_utc(dt):
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def build_followups(store, days=7, tab=None):
    """Return read-only follow-up candidates sent at least `days` ago without reply or permanent bounce.

    Rows missing `sent_at` are excluded from the candidate list and counted in `notes` so callers
    know older pre-tracking records exist without guessing their age.
    """
    if isinstance(days, bool) or not isinstance(days, int) or days <= 0:
        raise ValueError('--days must be a positive integer')

    now = _to_utc(store.clock())
    all_sent = store.message_rows(state='sent')

    tabs_by_recipient = {}
    for row in all_sent:
        key = row['recipient'].lower()
        tabs_by_recipient.setdefault(key, set()).add(row['tab'] or '(none)')

    blocked_cache = {}
    undated = 0
    selected = {}
    candidates = [r for r in all_sent if not tab or r['tab'] == tab]

    for row in candidates:
        sent_raw = row['sent_at']
        if not sent_raw:
            undated += 1
            continue
        sent_dt = _to_utc(datetime.fromisoformat(sent_raw))
        age_days = (now - sent_dt).total_seconds() / 86400
        if age_days < days:
            continue

        key = row['recipient'].lower()
        if key not in blocked_cache:
            blocked_cache[key] = store.blocked_reason(key)
        if blocked_cache[key] is not None:
            continue

        row_tab = row['tab'] or '(none)'
        other_tabs = sorted(t for t in tabs_by_recipient.get(key, set()) if t != row_tab)
        entry = {
            'tab': row_tab,
            'row': row['row_no'],
            'recipient': row['recipient'],
            'days_since_sent': int(age_days),
            'opened': bool(row['opens_real']),
            'tracking_enabled': bool(row['tracking_enabled']),
            'other_tabs': other_tabs,
            '_sent_dt': sent_dt,
            '_id': row['id'],
        }
        prev = selected.get(key)
        if prev is None or (entry['_sent_dt'], entry['_id']) < (prev['_sent_dt'], prev['_id']):
            selected[key] = entry

    items = sorted(selected.values(), key=lambda r: (r['_sent_dt'], r['_id']))
    for item in items:
        item.pop('_sent_dt', None)
        item.pop('_id', None)

    notes = []
    if undated:
        notes.append(f'{undated} sent message(s) have no send timestamp and were excluded')
    if items and any(not r['tracking_enabled'] for r in items):
        notes.append('some listed messages were sent without open tracking; opened may show no')
    return items, notes


def format_followups(items, notes):
    """Format follow-up candidates as a plain-text table."""
    if not items:
        return 'No follow-ups due.\n' + ''.join(f'  note: {n}\n' for n in notes)

    headers = ('TAB', 'ROW', 'RECIPIENT', 'DAYS', 'OPENED', 'NOTE')
    rows = []
    for item in items:
        row_str = '-' if item['row'] is None else str(item['row'])
        opened_str = 'yes' if item['opened'] else 'no'
        note_str = f"also in: {', '.join(item['other_tabs'])}" if item['other_tabs'] else ''
        rows.append((item['tab'], row_str, item['recipient'], str(item['days_since_sent']), opened_str, note_str))

    widths = [max(len(h), *(len(r[i]) for r in rows)) for i, h in enumerate(headers)]
    lines = ['  '.join(h.ljust(widths[i]) for i, h in enumerate(headers)).rstrip()]
    for r in rows:
        lines.append('  '.join(r[i].ljust(widths[i]) for i in range(len(headers))).rstrip())
    if notes:
        lines.append('')
        lines += [f'  note: {n}' for n in notes]
    return '\n'.join(lines) + '\n'
