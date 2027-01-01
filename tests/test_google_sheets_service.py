"""Unit tests for GoogleSheetsService helpers, using a fake Sheets service."""

import pytest

from services.google_sheets_service import GoogleSheetsService


class FakeRequest:
    def __init__(self, result=None):
        self.result = result or {}
        self.execute_kwargs = None

    def execute(self, **kwargs):
        self.execute_kwargs = kwargs
        return self.result


class FakeValues:
    def __init__(self, get_result=None):
        self.get_result = get_result or {}
        self.get_calls = []
        self.update_calls = []
        self.batch_update_calls = []
        self.requests = []

    def _request(self, result=None):
        request = FakeRequest(result)
        self.requests.append(request)
        return request

    def get(self, **kwargs):
        self.get_calls.append(kwargs)
        return self._request(self.get_result)

    def update(self, **kwargs):
        self.update_calls.append(kwargs)
        return self._request()

    def batchUpdate(self, **kwargs):
        self.batch_update_calls.append(kwargs)
        return self._request()


class FakeSpreadsheets:
    def __init__(self, values):
        self._values = values

    def values(self):
        return self._values


class FakeService:
    def __init__(self, values):
        self._spreadsheets = FakeSpreadsheets(values)

    def spreadsheets(self):
        return self._spreadsheets


def make_sheets(get_result=None):
    """Build the service without __init__, so no credentials or network are needed."""
    sheets = GoogleSheetsService.__new__(GoogleSheetsService)
    values = FakeValues(get_result)
    sheets.service = FakeService(values)
    return sheets, values


@pytest.mark.parametrize(
    ('index', 'expected'),
    [
        (0, 'A'),
        (1, 'B'),
        (25, 'Z'),
        (26, 'AA'),
        (27, 'AB'),
        (51, 'AZ'),
        (52, 'BA'),
        (701, 'ZZ'),
        (702, 'AAA'),
    ],
)
def test_column_letter(index, expected):
    assert GoogleSheetsService.column_letter(index) == expected


@pytest.mark.parametrize(
    ('tab', 'expected'),
    [
        ('Sheet1', "'Sheet1'"),
        ('My Sheet', "'My Sheet'"),
        ("O'Brien", "'O''Brien'"),
        ("Bob's Sheet", "'Bob''s Sheet'"),
    ],
)
def test_quote_tab(tab, expected):
    assert GoogleSheetsService.quote_tab(tab) == expected


def test_get_tab_values_quotes_tab_and_returns_values():
    rows = [['Name', 'Status'], ['Ada', 'Sent']]
    sheets, values = make_sheets(get_result={'values': rows})

    assert sheets.get_tab_values('sheet-123', "Bob's Sheet") == rows
    assert values.get_calls == [
        {'spreadsheetId': 'sheet-123', 'range': "'Bob''s Sheet'"}
    ]


def test_get_tab_values_returns_empty_list_when_no_values():
    sheets, values = make_sheets(get_result={})

    assert sheets.get_tab_values('sheet-123', 'Sheet1') == []
    assert values.get_calls == [
        {'spreadsheetId': 'sheet-123', 'range': "'Sheet1'"}
    ]


def test_update_cell_writes_one_quoted_cell_with_raw_value():
    sheets, values = make_sheets()

    cell = sheets.update_cell('sheet-123', "Bob's Sheet", 26, 3, 'Sent')

    assert cell == "'Bob''s Sheet'!AA3"
    assert values.update_calls == [
        {
            'spreadsheetId': 'sheet-123',
            'range': "'Bob''s Sheet'!AA3",
            'valueInputOption': 'RAW',
            'body': {'values': [['Sent']]},
        }
    ]
    assert values.batch_update_calls == []


def test_update_cells_sends_one_batch_update_with_raw_values():
    sheets, values = make_sheets()

    sheets.update_cells(
        'sheet-123',
        [
            ('Sheet1', 0, 2, 'Sent'),
            ("Bob's Sheet", 27, 3, 'Done'),
        ],
    )

    assert values.batch_update_calls == [
        {
            'spreadsheetId': 'sheet-123',
            'body': {
                'valueInputOption': 'RAW',
                'data': [
                    {'range': "'Sheet1'!A2", 'values': [['Sent']]},
                    {'range': "'Bob''s Sheet'!AB3", 'values': [['Done']]},
                ],
            },
        }
    ]
    assert values.update_calls == []
    assert len(values.requests) == 1
