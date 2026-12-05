"""Send-time template checks: a real send never starts while a mapped template is missing or still holds sample text.

Covers `send` and `daily --send`. Regression: `daily --send` used to skip the sample-text check, because it builds a
non-sending outreach for its plan and switches sending on later. And a missing template for a later tab used to stop
a `send` run only after earlier tabs had been emailed. Everything after the check is replaced by stubs that fail the
test if they are reached, so nothing here can sign in, open a database or send.
"""
import os
import shutil
import sys

import pytest

import main
import services.daily
import services.outreach_service
from services.email_template_service import EmailTemplateService

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLES = os.path.join(ROOT, 'templates', 'examples')
MAPPING = {'header_row': 1, 'merge_status_header': 'Merge status', 'sent_value': 'EMAIL_SENT',
           'tabs': {'A': {'template': 'founder', 'email_header': 'Email'},
                    'B': {'template': 'cold', 'email_header': 'Email'}}}


class Reached(Exception):
    """Raised by the stubs: the run got past the template check."""


def write(folder, name, text='Hi {{Name}}, this is my own wording.'):
    with open(os.path.join(folder, name), 'w', encoding='utf-8') as f:
        f.write(text)


@pytest.fixture
def folder(tmp_path):
    """A template folder with edited (sendable) templates for both mapped tabs."""
    for name in ('founder', 'founder_subject', 'cold', 'cold_subject'):
        write(tmp_path, f'{name}.txt')
    return str(tmp_path)


@pytest.fixture
def cli(monkeypatch, folder):
    """Run main.main() with `folder` as the templates and stubs after the check. Returns a runner."""
    monkeypatch.setattr(main, 'TEMPLATES_DIR', folder)
    monkeypatch.setattr(services.outreach_service, 'load_mapping', lambda *a, **k: MAPPING)

    def reached(*args, **kwargs):
        raise Reached()

    monkeypatch.setattr(main, 'build_store', reached)                       # the first step after the check
    monkeypatch.setattr('services.gmail_service.GmailService', reached)
    monkeypatch.setattr(services.daily, 'run_daily', reached)

    def run(argv, locks_open):
        monkeypatch.setattr(main, 'DRY_RUN', not locks_open)
        monkeypatch.setattr(main, 'ENABLE_EMAIL_SENDING', locks_open)
        monkeypatch.setattr(sys, 'argv', ['run.py', *argv])
        main.main()
    return run


SENDING_COMMANDS = [['send'], ['daily', '--send'], ['daily', '--send', '--yes']]


# --- send_problems: the one implementation every command uses --------------------------------------------------
def test_edited_templates_have_no_problems(folder):
    assert EmailTemplateService(folder).send_problems(['founder', 'cold']) == []


def test_a_missing_body_or_subject_is_reported_by_file_name(folder):
    os.remove(os.path.join(folder, 'cold.txt'))
    os.remove(os.path.join(folder, 'founder_subject.txt'))
    problems = EmailTemplateService(folder).send_problems(['founder', 'cold'])
    assert problems == ['these templates are missing: founder_subject.txt, cold.txt']


def test_sample_text_is_reported(folder):
    shutil.copy(os.path.join(EXAMPLES, 'founder.txt'), folder)
    problems = EmailTemplateService(folder).send_problems(['founder', 'cold'])
    assert problems == ['these templates still contain sample text ([Your ...]): founder.txt']


def test_a_tab_without_a_template_name_is_a_problem(folder):
    assert EmailTemplateService(folder).send_problems(['founder', '']) == [
        'a tab in tab_mapping.json has no template name']


def test_a_template_shared_by_two_tabs_is_reported_once(tmp_path):
    problems = EmailTemplateService(str(tmp_path)).send_problems(['cold', 'cold'])
    assert problems == ['these templates are missing: cold.txt, cold_subject.txt']


def test_a_missing_folder_reports_every_mapped_file(tmp_path):
    problems = EmailTemplateService(str(tmp_path / 'nope')).send_problems(['founder'])
    assert problems == ['these templates are missing: founder.txt, founder_subject.txt']


# --- the commands: refused before sign-in, database or any send --------------------------------------------------
@pytest.mark.parametrize('argv', SENDING_COMMANDS)
def test_sample_text_stops_a_sending_run_before_anything_else(cli, folder, capsys, argv):
    shutil.copy(os.path.join(EXAMPLES, 'founder.txt'), folder)
    with pytest.raises(SystemExit) as stop:
        cli(argv, locks_open=True)
    assert 'NOT SENDING' in str(stop.value) and 'founder.txt' in str(stop.value)
    assert 'Nothing was sent' in str(stop.value)


@pytest.mark.parametrize('argv', SENDING_COMMANDS)
def test_a_missing_template_for_a_later_tab_stops_the_run_before_the_first_tab(cli, folder, argv):
    os.remove(os.path.join(folder, 'cold_subject.txt'))                     # tab B; tab A is fine
    with pytest.raises(SystemExit) as stop:
        cli(argv, locks_open=True)
    assert 'NOT SENDING' in str(stop.value) and 'cold_subject.txt' in str(stop.value)


@pytest.mark.parametrize('argv', SENDING_COMMANDS)
def test_good_templates_let_a_sending_run_continue(cli, argv):
    with pytest.raises(Reached):
        cli(argv, locks_open=True)


@pytest.mark.parametrize('argv', [['daily'], ['daily', '--send'], ['preview']])
def test_runs_that_cannot_send_still_work_with_sample_templates(cli, folder, argv):
    """With the locks closed (or no --send) nothing can be sent, so samples are fine for a preview or report."""
    shutil.copy(os.path.join(EXAMPLES, 'founder.txt'), folder)
    with pytest.raises(Reached):
        cli(argv, locks_open=argv == ['daily'])


def test_send_with_the_locks_closed_still_refuses_before_the_check(cli, folder, capsys):
    shutil.copy(os.path.join(EXAMPLES, 'founder.txt'), folder)
    cli(['send'], locks_open=False)                                         # returns: nothing built at all
    assert 'Sending disabled' in capsys.readouterr().out
