"""Clear the Merge status cell that says BOUNCED, in every mapped tab: its value AND its formatting.

Safety rules:
- A cell is cleared ONLY if the tracking database holds a permanent bounce for that address. Otherwise the
  cell is kept and listed for you. Clearing a cell with no record elsewhere would let the sender email that
  address again, so a hand-typed BOUNCED is never cleared automatically.
- Only the Merge status cell changes. Other columns and rows are never touched.
- Preview unless apply=True. Takes the same run lock as sending and refreshing. Backs up every tab (CSV) first,
  re-reads the tabs right before writing (aborts if anything changed), and verifies the result afterwards.
- The tracking database is not changed, so the bounce is still remembered: the sender keeps skipping the
  address, and the refresh does not write BOUNCED back into the cleared cell.
"""
import csv
import os

from services.logger import get_logger

logger = get_logger(__name__)
TARGET = 'bounced'
FIELDS = 'userEnteredValue,userEnteredFormat,note,dataValidation'


def _col(values, header_row, name):
    header = values[header_row - 1] if len(values) >= header_row else []
    norm = [str(h).strip().casefold() for h in header]
    return norm.index(name.strip().casefold()) if name.strip().casefold() in norm else None


def find_bounced(values, cfg, tab, store):
    """Split the tab's BOUNCED rows into (status_col, to_clear, to_keep). Each item: tab, row, to, reason."""
    hrow = cfg['header_row']
    tcfg = cfg['tabs'][tab]
    e = _col(values, hrow, tcfg['email_header'])
    s = _col(values, hrow, cfg['merge_status_header'])
    if e is None or s is None:
        raise ValueError(f"[{tab}] cannot find the email or Merge status header")
    to_clear, to_keep = [], []
    for row_no in range(hrow + 1, len(values) + 1):
        row = values[row_no - 1]
        status = str(row[s]).strip() if s < len(row) else ''
        if status.casefold() != TARGET:
            continue
        email = str(row[e]).strip() if e < len(row) else ''
        item = {'tab': tab, 'row': row_no, 'to': email}
        if not email:
            to_keep.append({**item, 'reason': 'no email address in the row'})
        elif store is None or not store.has_bounce(email):
            to_keep.append({**item, 'reason': 'no bounce on record in the tracking database'})
        else:
            to_clear.append(item)
    return s, to_clear, to_keep


def tab_ids(service, sheet_id):
    meta = service.spreadsheets().get(spreadsheetId=sheet_id,
                                      fields='sheets.properties(sheetId,title)').execute(num_retries=5)
    return {x['properties']['title']: x['properties']['sheetId'] for x in meta.get('sheets', [])}


def clear_requests(sheet_num, col, rows):
    """One repeatCell per row: clears value, formatting, note and data validation of that single cell."""
    return [{'repeatCell': {
        'range': {'sheetId': sheet_num, 'startRowIndex': r - 1, 'endRowIndex': r,
                  'startColumnIndex': col, 'endColumnIndex': col + 1},
        'cell': {},
        'fields': FIELDS}} for r in rows]


def backup(values_by_tab, folder):
    os.makedirs(folder, exist_ok=True)
    for tab, values in values_by_tab.items():
        with open(os.path.join(folder, f"{tab.replace('/', '_')}.csv"), 'w', newline='', encoding='utf-8') as f:
            csv.writer(f).writerows(values)


def plan(sheets, sheet_id, cfg, store):
    """Read-only. Returns {tab: {'col', 'clear': [...], 'keep': [...], 'values'}} for each mapped tab present."""
    present = sheets.list_tabs(sheet_id)
    out = {}
    for tab in cfg['tabs']:
        if tab not in present:
            continue
        values = sheets.get_tab_values(sheet_id, tab)
        col, clear, keep = find_bounced(values, cfg, tab, store)
        out[tab] = {'col': col, 'clear': clear, 'keep': keep, 'values': values}
    return out


def apply_plan(service, sheets, sheet_id, cfg, store, planned, backup_dir):
    """Write the clears. Raises RuntimeError (and writes nothing more) if the sheet changed since planning."""
    tabs = {t: p for t, p in planned.items() if p['clear']}
    if not tabs:
        return {'cleared': 0, 'verified': True}
    for tab, p in tabs.items():   # nothing may have changed since the plan was made
        if sheets.get_tab_values(sheet_id, tab) != p['values']:
            raise RuntimeError(f"[{tab}] changed while planning; nothing was cleared. Run it again.")
    backup({t: p['values'] for t, p in planned.items()}, backup_dir)
    ids = tab_ids(service, sheet_id)
    requests = []
    for tab, p in tabs.items():
        requests += clear_requests(ids[tab], p['col'], [item['row'] for item in p['clear']])
    service.spreadsheets().batchUpdate(spreadsheetId=sheet_id,
                                       body={'requests': requests}).execute(num_retries=5)
    return {'cleared': sum(len(p['clear']) for p in tabs.values()), 'verified': verify(service, sheet_id, cfg,
                                                                                          store, tabs)}


def verify(service, sheet_id, cfg, store, tabs):
    """Re-read the cleared cells: value must be blank, format must be default, and kept rows must still say BOUNCED."""
    ok = True
    for tab, p in tabs.items():
        values = sheets_values(service, sheet_id, tab)
        for item in p['clear']:
            row = values[item['row'] - 1] if item['row'] - 1 < len(values) else []
            if p['col'] < len(row) and str(row[p['col']]).strip():
                ok = False
                logger.error(f"[{tab}] row {item['row']}: still has a value after clearing")
        for item in p['keep']:
            row = values[item['row'] - 1] if item['row'] - 1 < len(values) else []
            if not (p['col'] < len(row) and str(row[p['col']]).strip().casefold() == TARGET):
                ok = False
                logger.error(f"[{tab}] row {item['row']}: a kept BOUNCED row changed")
        ok = ok and formatting_clear(service, sheet_id, tab, p['col'], [i['row'] for i in p['clear']])
    return ok


def sheets_values(service, sheet_id, tab):
    res = service.spreadsheets().values().get(spreadsheetId=sheet_id,
                                              range=f"'{tab.replace(chr(39), chr(39) * 2)}'").execute(num_retries=5)
    return res.get('values', [])


def formatting_clear(service, sheet_id, tab, col, rows):
    """True if every cleared cell now has no user-entered format (background, font, borders, number format)."""
    if not rows:
        return True
    grid = service.spreadsheets().get(
        spreadsheetId=sheet_id, ranges=[f"'{tab.replace(chr(39), chr(39) * 2)}'"], includeGridData=True,
        fields='sheets.data.rowData.values.userEnteredFormat').execute(num_retries=5)
    row_data = grid['sheets'][0]['data'][0].get('rowData', [])
    ok = True
    for r in rows:
        cells = row_data[r - 1].get('values', []) if r - 1 < len(row_data) else []
        fmt = cells[col].get('userEnteredFormat', {}) if col < len(cells) else {}
        if fmt:
            ok = False
            logger.error(f"[{tab}] row {r}: formatting still present after clearing")
    return ok
