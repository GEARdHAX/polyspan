"""Tests for the Discord notification script (.github/scripts/discord_notify.py).

Everything here uses fake event data and a fake network opener. No test contacts Discord or GitHub, and the webhook
URL below is a made-up value.
"""
import importlib.util
import io
import json
import urllib.error
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / '.github' / 'scripts' / 'discord_notify.py'
WORKFLOW = ROOT / '.github' / 'workflows' / 'discord-notifications.yml'

_spec = importlib.util.spec_from_file_location('discord_notify', SCRIPT)
notify = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(notify)

FAKE_URL = 'https://discord.com/api/webhooks/123456789/fake-token_value'
SECRET = 'POLYSPAN_DISCORD_WEBHOOK_URL'


# ---------------------------------------------------------------- fake data

def user(login):
    return {'login': login, 'html_url': f'https://github.com/{login}'}


def repo():
    return {'full_name': 'GEARdHAX/polyspan', 'html_url': 'https://github.com/GEARdHAX/polyspan'}


def labels(*names):
    return [{'name': name} for name in names]


def pr_payload(action='closed', merged=True, draft=False, base='main', head_label='contributor:feat/thing',
               label_names=('wocs', 'level 3'), title='feat(ipc): Share versioned desktop contracts', **extra):
    pr = {
        'number': 30,
        'title': title,
        'html_url': 'https://github.com/GEARdHAX/polyspan/pull/30',
        'body': 'Closes #11',
        'draft': draft,
        'merged': merged,
        'merged_at': '2026-12-11T06:29:41Z' if merged else None,
        'closed_at': '2026-12-11T06:29:41Z',
        'created_at': '2026-12-10T12:00:00Z',
        'updated_at': '2026-12-11T01:00:00Z',
        'user': user('Nandaninaulaa'),
        'merged_by': user('GEARdHAX') if merged else None,
        'head': {'label': head_label, 'ref': head_label.split(':')[-1]},
        'base': {'ref': base},
        'labels': labels(*label_names),
    }
    pr.update(extra)
    return {'action': action, 'pull_request': pr, 'repository': repo(), 'sender': user('GEARdHAX')}


def issue_payload(action='opened', label_names=('enhancement', 'wocs', 'level 2', 'desktop'), assignees=(),
                  title='D3: Token in the OS keychain', body='Store the token safely.', state_reason=None, **extra):
    issue = {
        'number': 8,
        'title': title,
        'body': body,
        'html_url': 'https://github.com/GEARdHAX/polyspan/issues/8',
        'created_at': '2026-12-09T08:00:00Z',
        'updated_at': '2026-12-10T09:00:00Z',
        'closed_at': '2026-12-12T09:00:00Z',
        'state_reason': state_reason,
        'user': user('GEARdHAX'),
        'labels': labels(*label_names),
        'assignees': [user(a) for a in assignees],
    }
    issue.update(extra)
    payload = {'action': action, 'issue': issue, 'repository': repo(), 'sender': user('GEARdHAX')}
    if action == 'assigned':
        payload['assignee'] = user('priyanshiy1312-ui')
    return payload


def release_payload(action='published', draft=False, prerelease=False):
    return {
        'action': action,
        'release': {
            'tag_name': 'v0.1.0',
            'name': 'Polyspan 0.1.0',
            'body': '## Highlights\n- First tagged release',
            'html_url': 'https://github.com/GEARdHAX/polyspan/releases/tag/v0.1.0',
            'draft': draft,
            'prerelease': prerelease,
            'published_at': '2026-12-20T10:00:00Z',
            'author': user('GEARdHAX'),
        },
        'repository': repo(),
        'sender': user('GEARdHAX'),
    }


def fields_of(embed):
    return {item['name']: item['value'] for item in embed['fields']}


class FakeResponse:
    def __init__(self, status=204):
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *exc_info):
        return False


class FakeOpener:
    """Replays prepared outcomes (a response or an exception) and records the requests."""

    def __init__(self, *outcomes):
        self.outcomes = list(outcomes)
        self.requests = []

    def __call__(self, request, timeout=None):
        self.requests.append(request)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def http_error(code, headers=None):
    return urllib.error.HTTPError(FAKE_URL, code, 'error', headers or {}, io.BytesIO(b'{}'))


def write_event(tmp_path, payload):
    path = tmp_path / 'event.json'
    path.write_text(json.dumps(payload), encoding='utf-8')
    return str(path)


# ---------------------------------------------------------------- pull requests

def test_merged_pull_request_shows_branches_and_who_merged():
    payload = pr_payload(merged=True, base='desktop-app', head_label='Nandaninaulaa:feat/11-typed-ipc')
    embed = notify.build_embed('pull_request_target', payload)
    fields = fields_of(embed)
    assert embed['title'] == '🐾 Pull Request Merged!'
    assert embed['color'] == notify.LIME
    assert embed['description'] == '`feat(ipc): Share versioned desktop contracts`'
    assert embed['footer']['text'] == 'Polyspan • Open Source Project'
    assert embed['timestamp'] == '2026-12-11T06:29:41Z'
    assert fields['Pull request'] == '[#30](https://github.com/GEARdHAX/polyspan/pull/30)'
    assert fields['Contributor'] == '[Nandaninaulaa](https://github.com/Nandaninaulaa)'
    assert fields['Merged by'] == '[GEARdHAX](https://github.com/GEARdHAX)'
    assert 'Nandaninaulaa:feat/11-typed-ipc' in fields['Source branch']
    assert '`desktop-app`' in fields['Target branch']
    assert 'desktop app branch' in fields['Target branch']
    assert '`wocs`' in fields['Labels'] and '`level 3`' in fields['Labels']


def test_pull_request_closed_without_merging_is_not_reported_as_merged():
    embed = notify.build_embed('pull_request_target', pr_payload(merged=False))
    assert embed['title'] == '🚫 Pull Request Closed'
    assert embed['color'] == notify.RED
    assert 'without merging' in embed['description']
    assert 'Merged' not in json.dumps(embed)
    assert 'Closed by' in fields_of(embed)


def test_merge_is_detected_from_merged_at_when_the_flag_is_missing():
    payload = pr_payload(merged=True)
    del payload['pull_request']['merged']
    assert notify.build_embed('pull_request_target', payload)['title'] == '🐾 Pull Request Merged!'


def test_main_branch_target_has_no_desktop_note():
    embed = notify.build_embed('pull_request_target', pr_payload(base='main'))
    assert fields_of(embed)['Target branch'] == '`main`'


def test_new_pull_request_and_ready_for_review():
    opened = notify.build_embed('pull_request_target', pr_payload(action='opened', merged=False))
    assert opened['title'] == '🔔 New Pull Request'
    assert opened['color'] == notify.LAVENDER
    assert '[#30 feat(ipc): Share versioned desktop contracts]' in opened['description']
    ready_payload = pr_payload(action='ready_for_review', merged=False, draft=False)
    ready = notify.build_embed('pull_request_target', ready_payload)
    assert ready['title'] == '👀 Pull Request Ready for Review'


def test_draft_pull_request_is_announced_only_when_ready():
    assert notify.build_embed('pull_request_target', pr_payload(action='opened', merged=False, draft=True)) is None


@pytest.mark.parametrize('action', ['synchronize', 'edited', 'labeled', 'reopened', 'converted_to_draft'])
def test_noisy_pull_request_actions_are_ignored(action):
    assert notify.build_embed('pull_request_target', pr_payload(action=action)) is None


def test_plain_pull_request_event_name_is_also_understood():
    assert notify.build_embed('pull_request', pr_payload())['title'] == '🐾 Pull Request Merged!'


# ---------------------------------------------------------------- issues

def test_new_issue():
    embed = notify.build_embed('issues', issue_payload('opened'))
    fields = fields_of(embed)
    assert embed['title'] == '✨ New Issue Opened'
    assert embed['color'] == notify.LAVENDER
    assert embed['url'] == 'https://github.com/GEARdHAX/polyspan/issues/8'
    assert embed['description'].startswith('**[#8 D3: Token in the OS keychain](')
    assert 'Store the token safely.' in embed['description']
    assert fields['Assigned to'] == 'Not assigned yet'
    assert '`level 2`' in fields['Labels']


def test_new_issue_shows_an_assignee_when_there_is_one():
    embed = notify.build_embed('issues', issue_payload('opened', assignees=['Nandaninaulaa']))
    assert 'Nandaninaulaa' in fields_of(embed)['Assigned to']


def test_issue_assignment_shows_contributor_and_difficulty():
    embed = notify.build_embed('issues', issue_payload('assigned'))
    fields = fields_of(embed)
    assert embed['title'] == '👋 Task Assigned'
    assert fields['Contributor'] == '[priyanshiy1312-ui](https://github.com/priyanshiy1312-ui)'
    assert fields['Difficulty'] == '`level 2`'
    assert '`level 2`' not in fields['Labels']
    assert '`desktop`' in fields['Labels']
    assert embed['url'].endswith('/issues/8')


def test_assignment_without_a_level_label():
    embed = notify.build_embed('issues', issue_payload('assigned', label_names=('bug',)))
    assert fields_of(embed)['Difficulty'] == '—'


def test_closed_issue_completed_and_not_planned():
    done = notify.build_embed('issues', issue_payload('closed', state_reason='completed'))
    assert done['title'] == '✅ Issue Closed'
    assert done['color'] == notify.LIME
    skipped = notify.build_embed('issues', issue_payload('closed', state_reason='not_planned'))
    assert 'Not Planned' in skipped['title']
    assert skipped['color'] == notify.GREY


@pytest.mark.parametrize('action', ['edited', 'labeled', 'unassigned', 'reopened', 'deleted'])
def test_noisy_issue_actions_are_ignored(action):
    assert notify.build_embed('issues', issue_payload(action)) is None


# ---------------------------------------------------------------- releases, test event, other events

def test_release():
    embed = notify.build_embed('release', release_payload())
    fields = fields_of(embed)
    assert embed['title'] == '🚀 New Polyspan Release'
    assert embed['color'] == notify.LIME
    assert fields['Tag'] == '`v0.1.0`'
    assert fields['Published by'] == '[GEARdHAX](https://github.com/GEARdHAX)'
    assert fields['Type'] == 'Release'
    assert 'First tagged release' in embed['description']
    assert embed['timestamp'] == '2026-12-20T10:00:00Z'
    assert fields_of(notify.build_embed('release', release_payload(prerelease=True)))['Type'] == 'Pre-release'


def test_draft_or_other_release_actions_are_ignored():
    assert notify.build_embed('release', release_payload(draft=True)) is None
    assert notify.build_embed('release', release_payload(action='created')) is None


def test_manual_test_event_is_clearly_labelled():
    env = {'GITHUB_REPOSITORY': 'GEARdHAX/polyspan', 'GITHUB_ACTOR': 'me'}
    embed = notify.build_embed('workflow_dispatch', {}, env)
    assert 'Test' in embed['title']
    assert 'did not change any issue, pull request or release' in embed['description']


@pytest.mark.parametrize('event', ['push', 'issue_comment', 'pull_request_review', 'watch', ''])
def test_other_events_make_no_message(event):
    assert notify.build_embed(event, {'action': 'created'}) is None


# ---------------------------------------------------------------- mentions and limits

def test_message_never_pings_anyone():
    nasty = '@everyone @here <@123456789> <@&987654321>'
    payload = issue_payload('opened', title=nasty, body=nasty, label_names=('@everyone',))
    message = notify.build_message(notify.build_embed('issues', payload))
    assert message['allowed_mentions'] == {'parse': []}
    text = json.dumps(message, ensure_ascii=False)
    assert '@everyone' not in text
    assert '@here' not in text
    assert '<@1' not in text and '<@&9' not in text


def test_message_has_the_brand_name_and_no_avatar_unless_one_is_configured():
    message = notify.build_message(notify.build_embed('issues', issue_payload('opened')))
    assert message['username'] == 'Polyspan Updates'
    assert ('avatar_url' in message) == bool(notify.AVATAR_URL)


def test_clip():
    assert notify.clip('abc', 4) == 'abc'
    assert notify.clip('abcdef', 4) == 'abc…'
    assert notify.clip(None, 4) == ''


def test_embed_limits_hold_for_huge_input():
    payload = issue_payload(
        'opened',
        title='x' * 1000,
        body='y' * 20000,
        label_names=tuple('label-' + 'z' * 100 + str(i) for i in range(100)),
        assignees=['person' + str(i) for i in range(60)],
    )
    embed = notify.build_embed('issues', payload)
    assert len(embed['title']) <= 256
    assert len(embed['description']) <= 4096
    assert len(embed['fields']) <= 25
    for item in embed['fields']:
        assert 0 < len(item['name']) <= 256
        assert 0 < len(item['value']) <= 1024
    assert notify.embed_size(embed) <= 6000


def test_fit_shrinks_an_oversized_embed_to_discords_total():
    fields = [notify.field('n' * 256, 'v' * 1024) for _ in range(25)]
    embed = notify.make_embed('t' * 500, notify.LIME, description='d' * 5000, fields=fields)
    assert notify.embed_size(embed) <= 6000
    assert len(embed['title']) <= 256


def test_control_characters_and_html_comments_are_removed():
    embed = notify.build_embed('issues', issue_payload('opened', body='hello\x00<!-- hidden -->\x07 world'))
    assert 'hidden' not in embed['description']
    assert '\x00' not in embed['description'] and '\x07' not in embed['description']
    assert 'hello world' in embed['description']


# ---------------------------------------------------------------- webhook setting

@pytest.mark.parametrize('value', [None, '', '   '])
def test_missing_webhook_is_none(value):
    assert notify.validate_webhook_url(value) is None


def test_valid_webhook_is_returned_without_trailing_slash():
    assert notify.validate_webhook_url(FAKE_URL + '/') == FAKE_URL


def test_github_style_webhook_is_refused_without_echoing_it():
    with pytest.raises(notify.ConfigError) as error:
        notify.validate_webhook_url(FAKE_URL + '/github')
    assert '/github' in str(error.value)
    assert 'fake-token' not in str(error.value)


@pytest.mark.parametrize('value', ['https://example.com/api/webhooks/1/abc', 'http://discord.com/api/webhooks/1/abc',
                                   'not a url'])
def test_other_urls_are_refused_without_echoing_them(value):
    with pytest.raises(notify.ConfigError) as error:
        notify.validate_webhook_url(value)
    assert value not in str(error.value)


# ---------------------------------------------------------------- sending

def test_send_posts_json_with_a_user_agent():
    opener = FakeOpener(FakeResponse(204))
    notify.send(FAKE_URL, {'content': 'x'}, opener=opener, sleep=lambda s: None)
    request = opener.requests[0]
    assert request.get_method() == 'POST'
    assert request.get_header('Content-type') == 'application/json'
    assert request.get_header('User-agent').startswith('polyspan-updates')
    assert json.loads(request.data) == {'content': 'x'}


def test_send_error_status_raises_without_the_url():
    opener = FakeOpener(http_error(400))
    with pytest.raises(notify.NotifyError) as error:
        notify.send(FAKE_URL, {}, opener=opener, sleep=lambda s: None)
    assert '400' in str(error.value)
    assert 'fake-token' not in str(error.value)


def test_send_retries_once_when_discord_says_slow_down():
    sleeps = []
    opener = FakeOpener(http_error(429, {'Retry-After': '0.5'}), FakeResponse(204))
    notify.send(FAKE_URL, {}, opener=opener, sleep=sleeps.append)
    assert sleeps == [0.5]
    assert len(opener.requests) == 2


def test_send_gives_up_after_two_rate_limits():
    opener = FakeOpener(http_error(429), http_error(429))
    with pytest.raises(notify.NotifyError) as error:
        notify.send(FAKE_URL, {}, opener=opener, sleep=lambda s: None)
    assert '429' in str(error.value)
    assert len(opener.requests) == 2


@pytest.mark.parametrize('failure', [urllib.error.URLError('contains-a-secret-word'), TimeoutError('timed out')])
def test_send_network_failure_raises_without_details(failure):
    opener = FakeOpener(failure)
    with pytest.raises(notify.NotifyError) as error:
        notify.send(FAKE_URL, {}, opener=opener, sleep=lambda s: None)
    assert 'secret' not in str(error.value)
    assert 'fake-token' not in str(error.value)


def test_send_non_success_status_without_an_exception():
    opener = FakeOpener(FakeResponse(302))
    with pytest.raises(notify.NotifyError):
        notify.send(FAKE_URL, {}, opener=opener, sleep=lambda s: None)


# ---------------------------------------------------------------- main

def env_for(tmp_path, event, payload, **extra):
    env = {'GITHUB_EVENT_NAME': event, 'GITHUB_EVENT_PATH': write_event(tmp_path, payload)}
    env.update(extra)
    return env


def test_main_sends_one_message(tmp_path, capsys):
    opener = FakeOpener(FakeResponse(204))
    env = env_for(tmp_path, 'pull_request_target', pr_payload(), **{SECRET: FAKE_URL})
    assert notify.main(env, opener=opener, sleep=lambda s: None) == 0
    assert len(opener.requests) == 1
    body = json.loads(opener.requests[0].data)
    assert body['embeds'][0]['title'] == '🐾 Pull Request Merged!'
    assert body['allowed_mentions'] == {'parse': []}
    assert 'sent' in capsys.readouterr().out


@pytest.mark.parametrize('secret', [None, '', '  '])
def test_main_without_the_secret_skips_with_a_warning(tmp_path, capsys, secret):
    opener = FakeOpener()
    extra = {} if secret is None else {SECRET: secret}
    env = env_for(tmp_path, 'pull_request_target', pr_payload(), **extra)
    assert notify.main(env, opener=opener, sleep=lambda s: None) == 0
    assert opener.requests == []
    assert '::warning::' in capsys.readouterr().out


def test_main_with_a_github_style_secret_fails_clearly(tmp_path, capsys):
    opener = FakeOpener()
    env = env_for(tmp_path, 'pull_request_target', pr_payload(), **{SECRET: FAKE_URL + '/github'})
    assert notify.main(env, opener=opener, sleep=lambda s: None) == 1
    out = capsys.readouterr().out
    assert '::error::' in out
    assert 'fake-token' not in out
    assert opener.requests == []


def test_main_reports_discord_errors_without_the_secret(tmp_path, capsys):
    opener = FakeOpener(http_error(401))
    env = env_for(tmp_path, 'issues', issue_payload('opened'), **{SECRET: FAKE_URL})
    assert notify.main(env, opener=opener, sleep=lambda s: None) == 1
    out = capsys.readouterr().out
    assert '::error::' in out and '401' in out
    assert 'fake-token' not in out


def test_main_ignores_events_without_a_message(tmp_path):
    opener = FakeOpener()
    env = env_for(tmp_path, 'push', {'ref': 'refs/heads/main'}, **{SECRET: FAKE_URL})
    assert notify.main(env, opener=opener, sleep=lambda s: None) == 0
    assert opener.requests == []


def test_main_manual_test_run_sends_a_labelled_test_message():
    opener = FakeOpener(FakeResponse(204))
    env = {'GITHUB_EVENT_NAME': 'workflow_dispatch', 'GITHUB_REPOSITORY': 'GEARdHAX/polyspan', SECRET: FAKE_URL}
    assert notify.main(env, opener=opener, sleep=lambda s: None) == 0
    assert 'Test' in json.loads(opener.requests[0].data)['embeds'][0]['title']


def test_main_unreadable_event_file_fails(tmp_path, capsys):
    env = {'GITHUB_EVENT_NAME': 'issues', 'GITHUB_EVENT_PATH': str(tmp_path / 'missing.json'), SECRET: FAKE_URL}
    assert notify.main(env, opener=FakeOpener(), sleep=lambda s: None) == 1
    assert '::error::' in capsys.readouterr().out


# ---------------------------------------------------------------- workflow file guards

def test_workflow_never_checks_out_or_runs_pull_request_code():
    text = WORKFLOW.read_text(encoding='utf-8')
    assert 'github.event.pull_request.head' not in text
    assert 'github.head_ref' not in text
    assert 'pull_request.title' not in text and 'pull_request.body' not in text
    assert 'issue.title' not in text and 'issue.body' not in text
    assert 'ref: ${{ github.event.repository.default_branch }}' in text
    assert 'persist-credentials: false' in text


def test_workflow_has_read_only_permissions_and_uses_the_secret_in_one_place():
    text = WORKFLOW.read_text(encoding='utf-8')
    assert 'permissions:\n  contents: read\n' in text
    assert ': write' not in text
    assert text.count('secrets.POLYSPAN_DISCORD_WEBHOOK_URL') == 1
    assert 'https://discord' not in text
