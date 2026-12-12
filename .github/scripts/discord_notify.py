"""Send branded Discord notifications for GitHub events.

Used by .github/workflows/discord-notifications.yml. The script reads the event payload that GitHub Actions writes to
a file (GITHUB_EVENT_PATH), builds one Discord embed and posts it to the webhook named in the
POLYSPAN_DISCORD_WEBHOOK_URL environment variable.

Safety rules this file follows:
- It uses only the Python standard library, so nothing has to be installed.
- Text from issues, pull requests and releases is data. It is never run, never put into a shell command and never
  printed to the Actions log.
- The webhook URL is never printed or put into an error message.
- Discord is told not to ping anybody (allowed_mentions), and "@" is broken inside user text as a second guard.
- Every text is cut to Discord's embed limits.
- A missing secret skips the notification with a warning. A wrong or failing webhook fails the job with a clear error.
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

SECRET_NAME = 'POLYSPAN_DISCORD_WEBHOOK_URL'
USERNAME = 'Polyspan Updates'
# Left empty on purpose: the only public image is the wide website logo, which Discord would crop badly. Set this to
# the public address of a square mascot image once one is committed, for example a raw.githubusercontent.com link.
AVATAR_URL = ''
FOOTER = 'Polyspan • Open Source Project'
USER_AGENT = 'polyspan-updates (+https://github.com/GEARdHAX/polyspan)'
DESKTOP_BRANCH = 'desktop-app'

LIME = 0xC7F464
LAVENDER = 0xB9A5FF
RED = 0xF28B82
GREY = 0x9AA0A6

LEVEL_LABELS = ('level 1', 'level 2', 'level 3')

# Discord embed limits.
TITLE_LIMIT = 256
DESCRIPTION_LIMIT = 4096
FIELD_NAME_LIMIT = 256
FIELD_VALUE_LIMIT = 1024
FIELD_LIMIT = 25
TOTAL_LIMIT = 6000

_CONTROL = re.compile(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]')
_HTML_COMMENT = re.compile(r'<!--.*?-->', re.DOTALL)
_ISO_TIME = re.compile(r'^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d+)?(Z|[+-]\d{2}:\d{2})$')
_WEBHOOK = re.compile(r'^https://(?:ptb\.|canary\.)?(?:discord|discordapp)\.com/api/webhooks/\d+/[A-Za-z0-9_-]+$')


class ConfigError(Exception):
    """The webhook setting is present but not usable."""


class NotifyError(Exception):
    """Discord could not be reached or refused the message."""


# ---------------------------------------------------------------- text helpers

def clip(text, limit):
    """Cut text to at most `limit` characters, ending with an ellipsis when something was removed."""
    text = str(text or '')
    if len(text) <= limit:
        return text
    return text[: max(limit - 1, 0)].rstrip() + '…'


def clean(text):
    """Make untrusted multi-line text safe to show: no control characters, no HTML comments, no live mentions."""
    text = str(text or '')
    text = _HTML_COMMENT.sub('', text)
    text = text.replace('\r\n', '\n').replace('\r', '\n')
    text = _CONTROL.sub('', text)
    text = text.replace('@', '@​')
    text = re.sub(r'\n{3,}', '\n\n', text)
    return text.strip()


def inline(text):
    """Clean text and flatten it to one line."""
    return ' '.join(clean(text).split())


def code(text, limit=200):
    """Inline code span of untrusted text."""
    return '`' + clip(inline(text).replace('`', "'"), limit) + '`'


def safe_url(url):
    url = str(url or '')
    return url if url.startswith('https://') and ' ' not in url else ''


def link(label, url):
    label = inline(label).replace('[', '(').replace(']', ')')
    url = safe_url(url)
    return f'[{label}]({url})' if url else label


def _get(obj, *path, default=None):
    current = obj
    for key in path:
        if not isinstance(current, dict) or current.get(key) is None:
            return default
        current = current[key]
    return current


def user_link(user):
    login = _get(user, 'login') or 'unknown'
    url = safe_url(_get(user, 'html_url')) or 'https://github.com/' + urllib.parse.quote(str(login), safe='')
    return link(login, url)


def label_names(item):
    names = []
    for label in _get(item, 'labels', default=[]) or []:
        name = _get(label, 'name')
        if name:
            names.append(inline(name))
    return names


def split_labels(names):
    """Return (difficulty label or None, the other labels)."""
    level = next((n for n in names if n in LEVEL_LABELS), None)
    return level, [n for n in names if n not in LEVEL_LABELS]


def label_text(names):
    return ' '.join(code(n, 60) for n in names) if names else '—'


def stamp(value):
    """A valid ISO 8601 time for the embed: the event's own time when it looks right, otherwise now."""
    if isinstance(value, str) and _ISO_TIME.match(value):
        return value
    return datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')


def summary(body, limit):
    return clip(clean(body), limit)


# ---------------------------------------------------------------- embed helpers

def field(name, value, inline_field=True):
    value = clip(str(value or ''), FIELD_VALUE_LIMIT) or '—'
    return {'name': clip(name, FIELD_NAME_LIMIT), 'value': value, 'inline': inline_field}


def embed_size(embed):
    total = len(embed.get('title', '')) + len(embed.get('description', '')) + len(embed['footer']['text'])
    for item in embed.get('fields', []):
        total += len(item['name']) + len(item['value'])
    return total


def fit(embed):
    """Shrink an embed until it is inside Discord's 6000-character total."""
    while embed_size(embed) > TOTAL_LIMIT:
        description = embed.get('description', '')
        if len(description) > 200:
            embed['description'] = clip(description, len(description) - 200)
        elif embed['fields']:
            embed['fields'].pop()
        else:
            break
    return embed


def make_embed(title, color, *, url='', description='', fields=(), timestamp=None):
    embed = {
        'title': clip(title, TITLE_LIMIT),
        'color': color,
        'footer': {'text': FOOTER},
        'timestamp': stamp(timestamp),
        'fields': list(fields)[:FIELD_LIMIT],
    }
    if safe_url(url):
        embed['url'] = url
    if description:
        embed['description'] = clip(description, DESCRIPTION_LIMIT)
    return fit(embed)


def repo_field(payload):
    repo = payload.get('repository') or {}
    name = _get(repo, 'full_name') or 'unknown repository'
    return field('Repository', link(name, _get(repo, 'html_url')))


def heading(number, title, url):
    return '**' + link(f'#{number} {clip(inline(title), 200)}', url) + '**'


def branch_value(name):
    value = code(name, 100)
    return f'{value} · desktop app branch' if name == DESKTOP_BRANCH else value


# ---------------------------------------------------------------- issues

def issue_embed(action, payload):
    issue = payload.get('issue') or {}
    number = _get(issue, 'number', default='?')
    url = _get(issue, 'html_url', default='')
    names = label_names(issue)
    level, others = split_labels(names)
    head = heading(number, _get(issue, 'title', default='(no title)'), url)
    assignees = [user_link(a) for a in (issue.get('assignees') or [])]

    if action == 'opened':
        text = head
        body = summary(issue.get('body'), 300)
        if body:
            text += '\n\n' + body
        fields = [
            field('Author', user_link(issue.get('user'))),
            field('Assigned to', ', '.join(assignees) if assignees else 'Not assigned yet'),
            field('Labels', label_text(names), False),
            repo_field(payload),
        ]
        return make_embed('✨ New Issue Opened', LAVENDER, url=url, description=text, fields=fields,
                          timestamp=_get(issue, 'created_at'))

    if action == 'assigned':
        fields = [
            field('Contributor', user_link(payload.get('assignee'))),
            field('Difficulty', code(level) if level else '—'),
            field('Labels', label_text(others), False),
            repo_field(payload),
        ]
        return make_embed('👋 Task Assigned', LIME, url=url, description=head, fields=fields,
                          timestamp=_get(issue, 'updated_at'))

    if action == 'closed':
        not_planned = _get(issue, 'state_reason') == 'not_planned'
        title = '⏹️ Issue Closed (Not Planned)' if not_planned else '✅ Issue Closed'
        fields = [
            field('Closed by', user_link(payload.get('sender'))),
            field('Author', user_link(issue.get('user'))),
            field('Labels', label_text(names), False),
            repo_field(payload),
        ]
        return make_embed(title, GREY if not_planned else LIME, url=url, description=head, fields=fields,
                          timestamp=_get(issue, 'closed_at'))

    return None


# ---------------------------------------------------------------- pull requests

def pull_request_embed(action, payload):
    pr = payload.get('pull_request') or {}
    number = _get(pr, 'number', default='?')
    url = _get(pr, 'html_url', default='')
    title = _get(pr, 'title', default='(no title)')
    names = label_names(pr)
    source = _get(pr, 'head', 'label') or _get(pr, 'head', 'ref') or 'unknown'
    target = _get(pr, 'base', 'ref') or 'unknown'
    pr_link = link(f'#{number}', url)

    if action == 'closed':
        merged = bool(pr.get('merged')) or bool(pr.get('merged_at'))
        if merged:
            merged_by = _get(pr, 'merged_by') or payload.get('sender')
            fields = [
                field('Pull request', pr_link),
                field('Repository', repo_field(payload)['value']),
                field('Contributor', user_link(pr.get('user'))),
                field('Source branch', code(source, 100)),
                field('Target branch', branch_value(target)),
                field('Merged by', user_link(merged_by)),
                field('Labels', label_text(names), False),
            ]
            return make_embed('🐾 Pull Request Merged!', LIME, url=url, description=code(title, 400),
                              fields=fields, timestamp=_get(pr, 'merged_at'))
        fields = [
            field('Pull request', pr_link),
            field('Repository', repo_field(payload)['value']),
            field('Contributor', user_link(pr.get('user'))),
            field('Source branch', code(source, 100)),
            field('Target branch', branch_value(target)),
            field('Closed by', user_link(payload.get('sender'))),
            field('Labels', label_text(names), False),
        ]
        return make_embed('🚫 Pull Request Closed', RED, url=url,
                          description=code(title, 400) + '\n\nClosed **without merging**.', fields=fields,
                          timestamp=_get(pr, 'closed_at'))

    if action in ('opened', 'ready_for_review'):
        if action == 'opened' and pr.get('draft'):
            return None  # a draft is announced when it becomes ready for review
        heading_text = '🔔 New Pull Request' if action == 'opened' else '👀 Pull Request Ready for Review'
        text = heading(number, title, url)
        body = summary(pr.get('body'), 300)
        if body:
            text += '\n\n' + body
        fields = [
            field('Contributor', user_link(pr.get('user'))),
            field('Repository', repo_field(payload)['value']),
            field('Source branch', code(source, 100)),
            field('Target branch', branch_value(target)),
            field('Labels', label_text(names), False),
        ]
        stamp_key = 'created_at' if action == 'opened' else 'updated_at'
        return make_embed(heading_text, LAVENDER, url=url, description=text, fields=fields,
                          timestamp=_get(pr, stamp_key))

    return None


# ---------------------------------------------------------------- releases and test

def release_embed(action, payload):
    if action != 'published':
        return None
    release = payload.get('release') or {}
    if release.get('draft'):
        return None
    tag = _get(release, 'tag_name', default='(no tag)')
    name = _get(release, 'name') or tag
    url = _get(release, 'html_url', default='')
    text = '**' + link(name, url) + '**'
    notes = summary(release.get('body'), 700)
    if notes:
        text += '\n\n' + notes
    fields = [
        field('Tag', code(tag, 100)),
        field('Published by', user_link(release.get('author') or payload.get('sender'))),
        field('Type', 'Pre-release' if release.get('prerelease') else 'Release'),
        repo_field(payload),
    ]
    return make_embed('🚀 New Polyspan Release', LIME, url=url, description=text, fields=fields,
                      timestamp=_get(release, 'published_at'))


def test_embed(env):
    repo = inline(env.get('GITHUB_REPOSITORY') or 'GEARdHAX/polyspan')
    text = ('This is a **test message** from a manual run of the notification workflow. '
            'It did not change any issue, pull request or release.')
    fields = [
        field('Repository', link(repo, 'https://github.com/' + repo)),
        field('Triggered by', code(env.get('GITHUB_ACTOR') or 'unknown', 60)),
    ]
    return make_embed('🧪 Test notification', LAVENDER, description=text, fields=fields)


def build_embed(event_name, payload, env=None):
    """Return the embed for a supported event, or None when the event should not produce a message."""
    env = env if env is not None else {}
    action = payload.get('action') if isinstance(payload, dict) else None
    if event_name == 'workflow_dispatch':
        return test_embed(env)
    if not isinstance(payload, dict):
        return None
    if event_name == 'issues':
        return issue_embed(action, payload)
    if event_name in ('pull_request_target', 'pull_request'):
        return pull_request_embed(action, payload)
    if event_name == 'release':
        return release_embed(action, payload)
    return None


# ---------------------------------------------------------------- Discord

def build_message(embed):
    message = {
        'username': USERNAME,
        'allowed_mentions': {'parse': []},
        'embeds': [embed],
    }
    if AVATAR_URL:
        message['avatar_url'] = AVATAR_URL
    return message


def validate_webhook_url(value):
    """Return the clean webhook URL, None when the secret is empty, or raise ConfigError. Never echoes the value."""
    url = (value or '').strip().rstrip('/')
    if not url:
        return None
    if url.endswith('/github'):
        raise ConfigError(
            f'{SECRET_NAME} ends with /github. Use the original Discord webhook URL without that suffix.'
        )
    if not _WEBHOOK.match(url):
        raise ConfigError(f'{SECRET_NAME} does not look like a Discord webhook URL.')
    return url


def _retry_after(error):
    headers = getattr(error, 'headers', None)
    raw = headers.get('Retry-After') if headers else None
    try:
        return min(max(float(raw), 0.0), 10.0)
    except (TypeError, ValueError):
        return 1.0


def send(url, message, opener=urllib.request.urlopen, sleep=time.sleep):
    """Post the message. Retries once when Discord asks to slow down. Error text never contains the URL."""
    data = json.dumps(message).encode('utf-8')
    request = urllib.request.Request(
        url,
        data=data,
        method='POST',
        headers={'Content-Type': 'application/json', 'User-Agent': USER_AGENT},
    )
    for attempt in (1, 2):
        try:
            with opener(request, timeout=15) as response:
                status = getattr(response, 'status', 200)
        except urllib.error.HTTPError as error:
            if error.code == 429 and attempt == 1:
                sleep(_retry_after(error))
                continue
            raise NotifyError(f'Discord answered with status {error.code}.') from None
        except OSError:
            raise NotifyError('Could not reach Discord (network error).') from None
        if 200 <= status < 300:
            return
        raise NotifyError(f'Discord answered with status {status}.')
    raise NotifyError('Discord asked to slow down twice in a row.')


def main(env=None, opener=urllib.request.urlopen, sleep=time.sleep):
    env = os.environ if env is None else env
    event_name = env.get('GITHUB_EVENT_NAME', '')
    path = env.get('GITHUB_EVENT_PATH', '')
    payload = {}
    if path:
        try:
            with open(path, encoding='utf-8') as handle:
                payload = json.load(handle)
        except (OSError, ValueError):
            print('::error::Could not read the GitHub event payload.')
            return 1

    embed = build_embed(event_name, payload, env)
    if embed is None:
        print('No Discord notification is defined for this event.')
        return 0

    try:
        url = validate_webhook_url(env.get(SECRET_NAME))
    except ConfigError as error:
        print(f'::error::{error}')
        return 1
    if url is None:
        print(f'::warning::{SECRET_NAME} is not set, so no Discord notification was sent.')
        return 0

    try:
        send(url, build_message(embed), opener=opener, sleep=sleep)
    except NotifyError as error:
        print(f'::error::Discord notification failed. {error}')
        return 1
    print('Discord notification sent.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
