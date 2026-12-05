"""Simulated Google for demo homes: a local spreadsheet file and a Gmail that cannot send anything.

A demo home is a folder with a `.polyspan-demo` marker (create one with `python -m backend.demo create <folder>`).
In a demo home the application never builds the real Gmail or Sheets client:

* `DemoSheets` reads and writes `<home>/demo/sheet.json` (fictional people at reserved `example.*` domains).
* `DemoGmail.send_email` appends the message to `<home>/demo/outbox.jsonl` and returns a fake id. It refuses any
  address that is not at `example.com`, `example.org` or `example.net` (domains reserved for documentation, RFC 2606).

The same code paths as a real run are used for everything else (reservation, duplicate keys, refresh-before-send,
status write-back), which is what makes a demo a meaningful end-to-end check.
"""

from __future__ import annotations

import json
import os
import re
import threading
import uuid
from datetime import datetime, timezone

from services.google_sheets_service import GoogleSheetsService

DEMO_DOMAINS = ('example.com', 'example.org', 'example.net')
DEMO_SPREADSHEET_URL = 'https://docs.google.com/spreadsheets/d/demo-spreadsheet-0000000000/edit'

DEMO_SHEET = {
    'Prospects': [
        ['Name', 'Email', 'Company', 'Role', 'Merge status'],
        ['Ada Example', 'ada@example.com', 'Northwind Labs', 'Data Engineer', ''],
        ['Grace Sample', 'grace@example.org', 'Contoso Robotics', 'Platform Engineer', ''],
        ['Alan Placeholder', 'alan@example.net', 'Fabrikam Health', 'Backend Engineer', ''],
        ['Katherine Demo', 'katherine@example.com', '', 'Site Reliability Engineer', ''],
        ['Linus Testcase', 'not-an-address', 'Tailspin Toys', 'Developer Advocate', ''],
        ['Margaret Fixture', 'margaret@example.org', 'Adventure Works', 'Engineering Manager', 'EMAIL_SENT'],
    ],
    'Recruiters': [
        ['Recruiter', 'Email address', 'Agency', 'Merge status'],
        ['Barbara Mock', 'barbara@example.com', 'Wide World Talent', ''],
        ['Edsger Stub', 'edsger@example.net', 'Litware Search', ''],
    ],
}

_A1 = re.compile(r"^'((?:[^']|'')*)'(?:!(.+))?$")
_CELL = re.compile(r'^([A-Z]+)(\d+)$')
_ROW = re.compile(r'^(\d+):(\d+)$')
_lock = threading.Lock()


def _col_index(letters: str) -> int:
    n = 0
    for ch in letters:
        n = n * 26 + (ord(ch) - 64)
    return n - 1


class DemoSheets(GoogleSheetsService):
    """The subset of GoogleSheetsService that Polyspan uses, backed by a JSON file. Any spreadsheet id is accepted."""

    def __init__(self, path: str):  # noqa: D107 - deliberately does not call the real constructor (no network)
        self.path = path
        self.service = None

    def _load(self) -> dict:
        with open(self.path, encoding='utf-8') as f:
            return json.load(f)

    def _save(self, data: dict) -> None:
        tmp = self.path + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=1)
        os.replace(tmp, self.path)

    def list_tabs(self, sheet_id):
        return list(self._load())

    def get_sheet_data(self, sheet_id, range_name):
        tab, sub = self._parse(range_name)
        values = self._load().get(tab)
        if values is None:
            raise ValueError(f'Unable to parse range: {range_name}')
        if sub is None:
            return [list(r) for r in values]
        m = _ROW.match(sub)
        if m:
            first, last = int(m.group(1)), int(m.group(2))
            return [list(r) for r in values[first - 1:last]]
        m = _CELL.match(sub)
        if m:
            row, col = int(m.group(2)), _col_index(m.group(1))
            if row <= len(values) and col < len(values[row - 1]):
                return [[values[row - 1][col]]]
            return []
        raise ValueError(f'Unable to parse range: {range_name}')

    def update_status(self, sheet_id, range_name, status):
        tab, sub = self._parse(range_name)
        m = _CELL.match(sub or '')
        if not m:
            raise ValueError(f'Unable to parse range: {range_name}')
        with _lock:
            data = self._load()
            values = data[tab]
            row, col = int(m.group(2)), _col_index(m.group(1))
            while len(values) < row:
                values.append([])
            line = values[row - 1]
            while len(line) <= col:
                line.append('')
            line[col] = status
            self._save(data)

    def update_cells(self, sheet_id, cells):
        for tab, col, row, value in cells:
            self.update_cell(sheet_id, tab, col, row, value)

    @staticmethod
    def _parse(range_name):
        m = _A1.match(range_name)
        if not m:
            raise ValueError(f'Unable to parse range: {range_name}')
        return m.group(1).replace("''", "'"), m.group(2)


class DemoGmail:
    """Looks like GmailService to the sending engine. Nothing ever leaves the computer."""

    creds = None

    def __init__(self, outbox_path: str):
        self.outbox_path = outbox_path

    def send_email(self, to, subject, body, attachment_path=None, subtype='html', html_body=None):
        domain = str(to).rsplit('@', 1)[-1].lower()
        if domain not in DEMO_DOMAINS:
            raise ValueError('the demo Gmail only accepts example.com / example.org / example.net addresses')
        message_id = 'demo-' + uuid.uuid4().hex[:16]
        record = {'id': message_id, 'to': to, 'subject': subject, 'body': body,
                  'attachment': os.path.basename(attachment_path) if attachment_path else None,
                  'at': datetime.now(timezone.utc).isoformat(timespec='seconds')}
        with _lock, open(self.outbox_path, 'a', encoding='utf-8') as f:
            f.write(json.dumps(record, ensure_ascii=False) + '\n')
        return {'id': message_id, 'threadId': 'thread-' + message_id}

    # read side: a quiet inbox (no replies, no bounces)
    def inbound_thread_ids(self, days=15, max_messages=5000):
        return set()

    def get_thread_messages(self, thread_id):
        return []

    def get_message_meta(self, message_id):
        return None

    def find_bounces(self, days=45, max_messages=200):
        return []

    def find_replies(self, address, days=45):
        return []

    def first_sent_ms(self, address, days=45):
        return None


def demo_paths(home: str) -> tuple[str, str]:
    folder = os.path.join(home, 'demo')
    return os.path.join(folder, 'sheet.json'), os.path.join(folder, 'outbox.jsonl')


def demo_clients(home: str) -> tuple[DemoGmail, DemoSheets]:
    sheet, outbox = demo_paths(home)
    if not os.path.isfile(sheet):
        os.makedirs(os.path.dirname(sheet), exist_ok=True)
        DemoSheets(sheet)._save(DEMO_SHEET)
    return DemoGmail(outbox), DemoSheets(sheet)
