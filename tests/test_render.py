"""Tests for the offline `render` CLI command (issue #58)."""

import csv
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

import main
from services.email_template_service import EmailTemplateService

REPO_ROOT = Path(__file__).resolve().parents[1]


def _write_template(directory, name, subject, body):
    (directory / f'{name}_subject.txt').write_text(subject, encoding='utf-8')
    (directory / f'{name}.txt').write_text(body, encoding='utf-8')


def _run_cli(monkeypatch, templates_dir, argv):
    monkeypatch.setattr(main, 'TEMPLATES_DIR', str(templates_dir))
    monkeypatch.setattr(sys, 'argv', ['run.py', *argv])
    with pytest.raises(SystemExit) as exc:
        main.main()
    return exc.value.code


def test_render_complete_json_row(monkeypatch, tmp_path, capsys):
    _write_template(
        tmp_path,
        'founder',
        'Helping {{Company_Name}} as {{Job_Role}}',
        'Hi {{Founders_Name}}, excited about {{Company_Name}}.',
    )
    data_file = tmp_path / 'row.json'
    data_file.write_text(
        json.dumps(
            {
                'Founders_Name': 'Asha',
                'Company_Name': 'Northstar',
                'Job_Role': 'Backend Engineer',
            }
        ),
        encoding='utf-8',
    )

    code = _run_cli(
        monkeypatch,
        tmp_path,
        ['render', '--template', 'founder', '--data', str(data_file)],
    )

    captured = capsys.readouterr()
    assert code == 0
    assert 'Subject: Helping Northstar as Backend Engineer' in captured.out
    assert 'Hi Asha, excited about Northstar.' in captured.out
    assert captured.err == ''


def test_render_complete_csv_row(monkeypatch, tmp_path, capsys):
    _write_template(
        tmp_path,
        'cold',
        '{{Job_Role}} for {{Company_Name}}',
        'Hello {{Name}}, applying from {{Location}}.',
    )
    csv_file = tmp_path / 'row.csv'
    with open(csv_file, 'w', encoding='utf-8', newline='') as handle:
        writer = csv.DictWriter(handle, fieldnames=['Name', 'Company_Name', 'Job_Role', 'Location'])
        writer.writeheader()
        writer.writerow(
            {
                'Name': 'Rohan',
                'Company_Name': 'Kestrel',
                'Job_Role': 'Python Developer',
                'Location': 'Pune',
            }
        )

    code = _run_cli(
        monkeypatch,
        tmp_path,
        ['render', '--template', 'cold', '--data', str(csv_file)],
    )

    captured = capsys.readouterr()
    assert code == 0
    assert 'Subject: Python Developer for Kestrel' in captured.out
    assert 'Hello Rohan, applying from Pune.' in captured.out


@pytest.mark.parametrize('blank_value', ['', '   ', None])
def test_render_rejects_blank_or_null_value(monkeypatch, tmp_path, capsys, blank_value):
    _write_template(
        tmp_path,
        'founder',
        'Helping {{Company_Name}}',
        'Hi {{Founders_Name}}, welcome.',
    )
    data_file = tmp_path / 'row.json'
    data_file.write_text(
        json.dumps({'Founders_Name': blank_value, 'Company_Name': 'Northstar'}),
        encoding='utf-8',
    )

    code = _run_cli(
        monkeypatch,
        tmp_path,
        ['render', '--template', 'founder', '--data', str(data_file)],
    )

    captured = capsys.readouterr()
    assert code != 0
    assert 'Founders_Name' in captured.err
    assert 'Hi ' not in captured.out


def test_render_rejects_placeholder_syntax_inside_value(monkeypatch, tmp_path, capsys):
    _write_template(
        tmp_path,
        'founder',
        'Helping {{Company_Name}}',
        'Hi {{Founders_Name}}, welcome.',
    )
    data_file = tmp_path / 'row.json'
    data_file.write_text(
        json.dumps({'Founders_Name': 'Asha', 'Company_Name': '{{Injected}}'}),
        encoding='utf-8',
    )

    code = _run_cli(
        monkeypatch,
        tmp_path,
        ['render', '--template', 'founder', '--data', str(data_file)],
    )

    captured = capsys.readouterr()
    assert code != 0
    assert 'Injected' in captured.err


def test_render_missing_template_exits_nonzero(monkeypatch, tmp_path, capsys):
    data_file = tmp_path / 'row.json'
    data_file.write_text(json.dumps({'Name': 'Asha'}), encoding='utf-8')

    code = _run_cli(
        monkeypatch,
        tmp_path,
        ['render', '--template', 'does_not_exist', '--data', str(data_file)],
    )

    captured = capsys.readouterr()
    assert code != 0
    assert 'Template not found' in captured.err


def test_render_examples_single_and_all(monkeypatch, tmp_path, capsys):
    examples_dir = REPO_ROOT / 'templates' / 'examples'
    all_keys = {}
    for name in EmailTemplateService(str(examples_dir)).template_names():
        for kind in (f'{name}_subject', name):
            text = (examples_dir / f'{kind}.txt').read_text(encoding='utf-8')
            for placeholder in EmailTemplateService.placeholders(text):
                all_keys[placeholder] = f'val-{placeholder}'

    data_file = tmp_path / 'all.json'
    data_file.write_text(json.dumps(all_keys), encoding='utf-8')

    code_single = _run_cli(
        monkeypatch,
        tmp_path,
        ['render', '--examples', '--template', 'founder', '--data', str(data_file)],
    )
    out_single = capsys.readouterr().out
    assert code_single == 0
    assert 'Template: founder' in out_single
    assert 'val-Company_Name' in out_single

    code_all = _run_cli(
        monkeypatch,
        tmp_path,
        ['render', '--examples', '--data', str(data_file)],
    )
    out_all = capsys.readouterr().out
    assert code_all == 0
    for expected in ('Template: cold', 'Template: followup', 'Template: founder', 'Template: recruiter'):
        assert expected in out_all


def test_render_never_calls_build_outreach_or_gmail_service(monkeypatch, tmp_path):
    _write_template(tmp_path, 'founder', 'Hi {{Name}}', 'Body for {{Name}}.')
    data_file = tmp_path / 'row.json'
    data_file.write_text(json.dumps({'Name': 'Asha'}), encoding='utf-8')

    def forbid(*args, **kwargs):
        raise AssertionError('network or outreach pipeline must not be called by render')

    monkeypatch.setattr(main, 'build_outreach', forbid)
    monkeypatch.setitem(sys.modules, 'services.gmail_service', None)

    code = _run_cli(
        monkeypatch,
        tmp_path,
        ['render', '--template', 'founder', '--data', str(data_file)],
    )
    assert code == 0


def test_render_subprocess_needs_no_credentials(tmp_path):
    data_file = tmp_path / 'founder.json'
    data_file.write_text(
        json.dumps(
            {
                'Founders_Name': 'Asha',
                'Company_Name': 'Northstar',
                'One_Specific_Thing_About_Their_Product_Or_Mission': 'your CLI launch',
                'Job_Role': 'Backend Engineer',
                'Location': 'Bengaluru',
                'One_Concrete_Achievement_With_A_Number': 'cut API latency by 40%',
            }
        ),
        encoding='utf-8',
    )
    env = dict(os.environ, POLYSPAN_HOME=str(tmp_path))
    env.pop('GOOGLE_SHEET_ID', None)

    proc = subprocess.run(
        [sys.executable, 'run.py', 'render', '--examples', '--template', 'founder', '--data', str(data_file)],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=60,
    )

    assert proc.returncode == 0, proc.stderr
    assert 'Subject: Helping Northstar as your next Backend Engineer' in proc.stdout
    assert 'Hi Asha,' in proc.stdout


def test_render_rejects_missing_target_or_bad_csv(monkeypatch, tmp_path, capsys):
    code_no_target = _run_cli(monkeypatch, tmp_path, ['render'])
    assert code_no_target == 2
    assert 'pass --template NAME or --examples' in capsys.readouterr().err

    two_rows = tmp_path / 'two.csv'
    two_rows.write_text('Name\nA\nB\n', encoding='utf-8')
    _write_template(tmp_path, 'founder', 'Hi {{Name}}', 'Body {{Name}}.')
    code_bad_csv = _run_cli(
        monkeypatch,
        tmp_path,
        ['render', '--template', 'founder', '--data', str(two_rows)],
    )
    assert code_bad_csv == 2
    assert 'one row' in capsys.readouterr().err

