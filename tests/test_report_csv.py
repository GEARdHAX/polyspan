"""Tests for `track report --csv`."""
import csv
import sys

import pytest

import main
from services.reports import build_report, to_csv_rows
from services.tracking_store import TrackingStore


@pytest.fixture
def store(tmp_path):
    store = TrackingStore(str(tmp_path / 'tracking.db'))
    store.init()
    return store


def add_sent(store, tab, tracked=True):
    _, row = store.reserve_send(send_key=f'{tab}|a@example.com', tab=tab, row_no=2, recipient='a@example.com',
                                campaign='camp', subject='Hello', tracking_enabled=tracked)
    store.finalize_sent(row['id'], 'gm-1', 'th-1')


def csv_dicts(store):
    table, _ = build_report(store, by='tab')
    header, *rows = to_csv_rows(table)
    return [dict(zip(header, row)) for row in rows]


def run_report(monkeypatch, store, *options):
    monkeypatch.setattr(main, 'build_store', lambda: (store, None))
    monkeypatch.setattr(sys, 'argv', ['run.py', 'track', 'report', '--by', 'tab', *options])
    main.main()


def test_rows_have_the_same_numbers_as_the_report(store):
    add_sent(store, 'HR')
    hr, total = csv_dicts(store)
    assert (hr['GROUP'], hr['SENT'], hr['OPENS'], hr['OPEN%']) == ('HR', 1, 0, '0.0%')
    assert (total['GROUP'], total['SENT']) == ('TOTAL', 1)


def test_values_that_cannot_be_computed_are_empty(store):
    add_sent(store, 'HR', tracked=False)
    hr = csv_dicts(store)[0]
    assert hr['SENT'] == 1
    assert [hr[name] for name in ('OPENS', 'CLICKS', 'OPEN%', 'CLICK%', 'BNC%', 'RPL%')] == [''] * 6


def test_an_empty_report_has_only_the_header():
    assert len(to_csv_rows([])) == 1


@pytest.mark.parametrize('name', ['=1+1', '+1', '-1', '@SUM(A1)'])
def test_formula_like_names_are_escaped(store, name):
    add_sent(store, name)
    assert csv_dicts(store)[0]['GROUP'] == "'" + name


def test_csv_option_writes_the_table_to_a_file(monkeypatch, tmp_path, store):
    add_sent(store, 'HR')
    path = tmp_path / 'report.csv'
    run_report(monkeypatch, store, '--csv', str(path))
    with open(path, newline='', encoding='utf-8') as f:
        rows = list(csv.reader(f))
    assert [row[:2] for row in rows] == [['GROUP', 'SENT'], ['HR', '1'], ['TOTAL', '1']]


def test_an_existing_file_is_only_replaced_with_force(monkeypatch, tmp_path, store):
    path = tmp_path / 'report.csv'
    path.write_text('keep me', encoding='utf-8')
    with pytest.raises(SystemExit) as error:
        run_report(monkeypatch, store, '--csv', str(path))
    assert error.value.code == 1
    assert path.read_text(encoding='utf-8') == 'keep me'

    run_report(monkeypatch, store, '--csv', str(path), '--force')
    assert path.read_text(encoding='utf-8').startswith('GROUP,SENT')


def test_printed_report_is_the_same_with_and_without_csv(monkeypatch, tmp_path, capsys, store):
    add_sent(store, 'HR')
    run_report(monkeypatch, store)
    plain = capsys.readouterr().out
    run_report(monkeypatch, store, '--csv', str(tmp_path / 'report.csv'))
    assert capsys.readouterr().out.startswith(plain)