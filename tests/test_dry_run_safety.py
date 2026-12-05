"""Dry-run safety: with the safety locks closed (the default, and the development configuration) NO real email can be
sent by accident. Every check uses fakes or a child process with a scrubbed environment; nothing real is contacted."""
import os
import subprocess
import sys
from types import SimpleNamespace

import pytest

import main
from services.gmail_service import GmailService
from tests.test_outreach import sheet_data
from tests.test_refresh_and_send import CampaignGmail, Env
from tests.test_tracking_integration import FakeSheetsRW

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SAFETY_VARIABLES = ('DRY_RUN', 'ENABLE_EMAIL_SENDING', 'RESUME_PATH', 'GOOGLE_SHEET_ID')


def settings_in_a_clean_process(env_file):
    """What config.py and tracking_settings.py report in a fresh Python started with only `env_file` selected."""
    env = {k: v for k, v in os.environ.items()
           if k not in SAFETY_VARIABLES and not k.startswith('TRACKING_') and k != 'POLYSPAN_ENV_FILE'}
    env['POLYSPAN_ENV_FILE'] = env_file
    code = (f"import sys; sys.path.insert(0, {ROOT!r}); import config; "
            "from services.tracking_settings import load_settings; s = load_settings(); "
            "print(config.DRY_RUN, config.ENABLE_EMAIL_SENDING, s.enabled, s.track_clicks, s.base_url == '')")
    out = subprocess.run([sys.executable, '-c', code], cwd=ROOT, env=env, capture_output=True, text=True, timeout=60)
    assert out.returncode == 0, out.stderr[-400:]
    return out.stdout.split()


# --- configuration defaults -------------------------------------------------------------------------------------
def test_with_no_env_file_the_code_defaults_are_safe():
    dry, enable, tracking, _clicks, _no_url = settings_in_a_clean_process(os.path.join(ROOT, 'no-such-file.env'))
    assert (dry, enable, tracking) == ('True', 'False', 'False')


def test_the_development_example_is_dry_run_with_sending_and_tracking_off():
    dry, enable, tracking, clicks, no_url = settings_in_a_clean_process('.env.dev.example')
    assert (dry, enable, tracking, clicks) == ('True', 'False', 'False', 'False')
    assert no_url == 'True'                       # and it does not pick up the production tracking address


def test_the_example_files_contain_no_real_looking_secrets():
    for name in ('.env.example', '.env.dev.example'):
        text = open(os.path.join(ROOT, name), encoding='utf-8').read().lower()
        assert 'dry_run=true' in text and 'enable_email_sending=false' in text, name
        for marker in ('ya29.', 'gocspx', 'refresh_token', 'client_secret'):
            assert marker not in text, (name, marker)


def test_conftest_isolated_this_test_run_from_the_real_env_file():
    assert not os.path.exists(os.environ['POLYSPAN_ENV_FILE'])


# --- the test suite itself can never send ------------------------------------------------------------------------
def test_the_real_gmail_send_is_blocked_inside_tests():
    gmail = GmailService.__new__(GmailService)          # no credentials, no network
    with pytest.raises(AssertionError, match='real email'):
        gmail.send_email('someone@example.com', 'subject', 'body')


# --- the command line refuses to send while a lock is closed -----------------------------------------------------
class Spy:
    """Replaces build_outreach: records every call and refuses to hand out a sending outreach."""

    def __init__(self):
        self.calls, self.guards = [], []

    def __call__(self, send, need_read=False, guard=None):
        self.calls.append(send)
        self.guards.append(send if guard is None else guard)
        return None, SimpleNamespace(cfg={'tabs': {'02 - CEO and Founder': {}}}, resend=None)


LOCKS = [(True, True), (False, False), (True, False)]      # (DRY_RUN, ENABLE_EMAIL_SENDING): all keep sending closed


@pytest.mark.parametrize('dry_run, enabled', LOCKS)
def test_send_refuses_without_building_anything(monkeypatch, capsys, dry_run, enabled):
    spy = Spy()
    monkeypatch.setattr(main, 'DRY_RUN', dry_run)
    monkeypatch.setattr(main, 'ENABLE_EMAIL_SENDING', enabled)
    monkeypatch.setattr(main, 'build_outreach', spy)
    monkeypatch.setattr(sys, 'argv', ['run.py', 'send'])
    main.main()
    assert spy.calls == []
    assert 'Sending disabled' in capsys.readouterr().out


@pytest.mark.parametrize('dry_run, enabled', LOCKS)
def test_resend_apply_refuses_to_build_a_sending_outreach(monkeypatch, capsys, dry_run, enabled):
    spy = Spy()
    monkeypatch.setattr(main, 'DRY_RUN', dry_run)
    monkeypatch.setattr(main, 'ENABLE_EMAIL_SENDING', enabled)
    monkeypatch.setattr(main, 'build_outreach', spy)
    monkeypatch.setattr(sys, 'argv', ['run.py', 'resend', '--tab', '02', '--rows', '5-6', '--apply'])
    main.main()
    assert True not in spy.calls                        # only the read-only preview outreach may have been built
    assert 'Sending disabled' in capsys.readouterr().out


@pytest.mark.parametrize('dry_run, enabled', LOCKS + [(False, True)])
def test_daily_send_is_told_whether_the_locks_are_open(monkeypatch, dry_run, enabled):
    expected = (not dry_run) and enabled
    seen = {}

    def fake_run_daily(outreach, cfg, lock_path, log_path, **kwargs):
        seen.update(kwargs)
        return {'status': 'LOCKED'}

    monkeypatch.setattr(main, 'DRY_RUN', dry_run)
    monkeypatch.setattr(main, 'ENABLE_EMAIL_SENDING', enabled)
    monkeypatch.setattr(main, 'build_outreach', Spy())
    monkeypatch.setattr('services.daily.run_daily', fake_run_daily)
    monkeypatch.setattr(sys, 'argv', ['run.py', 'daily', '--send', '--yes'])
    with pytest.raises(SystemExit):
        main.main()
    assert seen['locks_open'] is expected               # run_daily itself never sends when this is False (test_daily)


# --- the sending code only sends when it was built to send -------------------------------------------------------
class PreviewNeverSends(Env):
    def test_a_non_sending_outreach_reserves_nothing_sends_nothing_and_writes_nothing(self):
        sheets, gmail = FakeSheetsRW(sheet_data()), CampaignGmail()
        outreach = self.outreach(sheets, gmail)
        outreach.send_enabled = False                   # what `preview` / the daily report use
        results = outreach.process_all()
        self.assertTrue(any(r['status'] == 'PREVIEW' for r in results))
        self.assertEqual((gmail.attempts, gmail.sent), ([], []))
        self.assertEqual(sheets.updates, [])
        self.assertEqual(self.store.message_rows(), [])

    def test_a_non_sending_resend_preview_sends_nothing(self):
        from tests.test_resend import TAB, data
        sheets, gmail = FakeSheetsRW(data()), CampaignGmail()
        outreach = self.outreach(sheets, gmail)
        outreach.send_enabled = False
        outreach.resend = (TAB, 2, set(range(2, 10)))
        outreach.process_all()
        self.assertEqual((gmail.attempts, sheets.updates, self.store.message_rows()), ([], [], []))


if __name__ == '__main__':
    pytest.main([__file__])
