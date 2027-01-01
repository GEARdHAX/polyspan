"""The sending window: parsing, opening hours, and the commands that refuse to send outside it. Nothing real is sent."""
import sys
from datetime import datetime, timedelta, timezone

import pytest

import main
from services.send_window import load_window
from tests.test_daily import DailyBase
from tests.test_dry_run_safety import Spy
from tests.test_outreach import sheet_data
from tests.test_refresh_and_send import CampaignGmail
from tests.test_tracking_integration import FakeSheetsRW

BERLIN = 'Europe/Berlin'
DAY = load_window('09:00-18:00', BERLIN)
NIGHT = load_window('22:00-06:00', BERLIN)


def berlin(text):
    return datetime.fromisoformat(text).replace(tzinfo=DAY.zone)


# --- settings ----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize('window, zone', [('', ''), (None, None), ('  ', ' ')])
def test_unset_means_no_restriction(window, zone):
    assert load_window(window, zone) is None


@pytest.mark.parametrize('window, zone, message', [
    ('09:00-18:00', '', 'both'),
    ('', BERLIN, 'both'),
    ('9-18', BERLIN, 'not a window'),
    ('9:00-18:00', BERLIN, 'not a window'),
    ('09:00-24:00', BERLIN, 'not a window'),
    ('09:60-18:00', BERLIN, 'not a window'),
    ('09:00-18:00-20:00', BERLIN, 'not a window'),
    ('09:00-09:00', BERLIN, 'same time'),
    ('09:00-18:00', 'Europe/Nowhere', 'was not found'),
    ('09:00-18:00', 'Europe', 'was not found'),
    ('09:00-18:00', '../etc/passwd', 'was not found'),
])
def test_unusable_settings_are_rejected(window, zone, message):
    with pytest.raises(ValueError, match=message):
        load_window(window, zone)


# --- opening hours -----------------------------------------------------------------------------------------------
@pytest.mark.parametrize('window, clock, is_open', [
    (DAY, '08:59:59', False), (DAY, '09:00:00', True), (DAY, '17:59:59', True), (DAY, '18:00:00', False),
    (NIGHT, '21:59:59', False), (NIGHT, '22:00:00', True), (NIGHT, '00:00:00', True),
    (NIGHT, '05:59:59', True), (NIGHT, '06:00:00', False), (NIGHT, '12:00:00', False),
])
def test_the_start_is_included_and_the_end_is_not(window, clock, is_open):
    assert window.is_open(berlin(f'2027-01-04 {clock}')) is is_open


def test_the_hours_are_those_of_the_window_timezone():
    assert DAY.is_open(datetime(2027, 1, 4, 8, 30, tzinfo=timezone.utc))         # 09:30 in Berlin
    assert not DAY.is_open(datetime(2027, 1, 4, 17, 30, tzinfo=timezone.utc))    # 18:30 in Berlin


@pytest.mark.parametrize('window, now, opens', [
    (DAY, '2027-01-04 07:15:30', '2027-01-04 09:00'),
    (DAY, '2027-01-04 18:00:00', '2027-01-05 09:00'),
    (NIGHT, '2027-01-04 06:00:00', '2027-01-04 22:00'),
])
def test_next_open(window, now, opens):
    assert window.next_open(berlin(now)) == berlin(opens)


def test_the_window_follows_the_clock_change():
    # Berlin moves from UTC+1 to UTC+2 on 2027-03-28, so 09:00 there is 08:00 UTC before and 07:00 UTC after.
    assert DAY.next_open(berlin('2027-03-27 03:00')).astimezone(timezone.utc).hour == 8
    after = DAY.next_open(berlin('2027-03-27 20:00'))
    assert after == datetime(2027, 3, 28, 7, 0, tzinfo=timezone.utc)
    assert DAY.is_open(after) and not DAY.is_open(after - timedelta(seconds=1))


def test_a_start_time_skipped_by_the_clock_change_opens_when_the_clock_jumps():
    window = load_window('02:30-05:00', BERLIN)                                  # 02:00-03:00 does not exist that day
    assert window.next_open(berlin('2027-03-28 01:00')) == datetime(2027, 3, 28, 1, 0, tzinfo=timezone.utc)


def test_the_refusal_says_when_the_window_next_opens():
    assert DAY.refusal(berlin('2027-01-04 10:00')) is None
    message = DAY.refusal(berlin('2027-01-04 20:05'))
    assert '20:05' in message and '09:00-18:00 Europe/Berlin' in message and 'Tue 2027-01-05 09:00 CET' in message


# --- the command line ----------------------------------------------------------------------------------------------
SENDING = [['send'], ['daily', '--send', '--yes'], ['resend', '--tab', '02', '--rows', '5-6', '--apply']]
NOT_SENDING = [['preview'], ['daily'], ['resend', '--tab', '02', '--rows', '5-6']]


class Reached(Exception):
    """Raised instead of building an outreach: the command got past the window check."""


@pytest.fixture
def cli(monkeypatch):
    """Run main.main() at a Berlin time with the window 09:00-18:00. Returns (runner, build_outreach calls)."""
    calls = []

    def stop(send, need_read=False, guard=None):
        calls.append(send)
        raise Reached()

    def run(argv, clock, locks_open=True, window='09:00-18:00', build=stop):
        monkeypatch.setattr(main, 'DRY_RUN', not locks_open)
        monkeypatch.setattr(main, 'ENABLE_EMAIL_SENDING', locks_open)
        monkeypatch.setattr(main, 'SEND_WINDOW', window)
        monkeypatch.setattr(main, 'SEND_TIMEZONE', BERLIN)
        monkeypatch.setattr(main, 'utc_now', lambda: berlin(f'2027-01-04 {clock}'))
        monkeypatch.setattr(main, 'build_outreach', build)
        monkeypatch.setattr(sys, 'argv', ['run.py', *argv])
        main.main()
    return run, calls


@pytest.mark.parametrize('argv', SENDING)
def test_sending_outside_the_window_is_refused_before_anything_is_built(cli, argv):
    run, calls = cli
    with pytest.raises(SystemExit, match='NOT SENDING.*next opens Tue 2027-01-05 09:00'):
        run(argv, '20:00')
    assert calls == []


@pytest.mark.parametrize('argv', SENDING)
def test_sending_inside_the_window_goes_on(cli, argv):
    with pytest.raises(Reached):
        cli[0](argv, '10:00')


@pytest.mark.parametrize('argv', SENDING)
def test_ignore_window_overrides_the_check_and_is_shown(cli, capsys, argv):
    with pytest.raises(Reached):
        cli[0]([*argv, '--ignore-window'], '20:00')
    assert 'Sending window 09:00-18:00 Europe/Berlin is IGNORED for this run' in capsys.readouterr().out


@pytest.mark.parametrize('argv', NOT_SENDING)
def test_previews_and_reports_are_never_blocked(cli, argv):
    with pytest.raises(Reached):
        cli[0](argv, '20:00')


@pytest.mark.parametrize('clock', ['10:00', '20:00'])
def test_ignore_window_does_not_open_the_safety_locks(cli, capsys, clock):
    run, calls = cli
    run(['send', '--ignore-window'], clock, locks_open=False)
    assert calls == []
    assert 'Sending disabled' in capsys.readouterr().out


def test_an_invalid_window_stops_at_start_up(cli):
    run, calls = cli
    with pytest.raises(SystemExit, match='Invalid sending window: SEND_WINDOW=\'nine to five\''):
        run(['preview'], '10:00', window='nine to five')
    assert calls == []


@pytest.mark.parametrize('extra, passed', [([], '09:00-18:00 Europe/Berlin'), (['--ignore-window'], 'None')])
def test_daily_is_given_the_window_for_its_last_check(cli, monkeypatch, extra, passed):
    seen = {}

    def fake_run_daily(outreach, cfg, lock_path, log_path, **kwargs):
        seen.update(kwargs)
        return {'status': 'PREVIEW'}

    monkeypatch.setattr('services.daily.run_daily', fake_run_daily)
    with pytest.raises(SystemExit):
        cli[0](['daily', '--send', *extra], '10:00', build=Spy())
    assert str(seen['window']) == passed


# --- daily: the prompt can wait for hours ----------------------------------------------------------------------------
class DailyPrompt(DailyBase):
    def confirm_at(self, clock):
        sheets, gmail = FakeSheetsRW(sheet_data()), CampaignGmail()
        result, _ = self.daily(sheets, gmail, send=True, locks_open=True, ask=self.ask_with('SEND 1'),
                               window=DAY, now=lambda: berlin(f'2027-01-04 {clock}'))
        return result, gmail

    def test_nothing_is_sent_if_the_window_closed_while_the_prompt_was_waiting(self):
        result, gmail = self.confirm_at('18:00')
        self.assertEqual((result['status'], gmail.attempts), ('WINDOW_CLOSED', []))
        self.assertIn('NOT SENDING', self.text)

    def test_sending_goes_on_while_the_window_is_open(self):
        result, gmail = self.confirm_at('17:59')
        self.assertEqual((result['status'], len(gmail.attempts)), ('SENT', 1))
