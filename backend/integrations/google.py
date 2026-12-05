"""Gmail and Sheets clients for a context: the real ones (your own OAuth client), or the demo ones in a demo home."""

from __future__ import annotations

import json
import os

from backend.application.context import AppContext
from backend.application.errors import AuthRequiredError

# Everything the desktop app may do needs these, so sign-in asks for them once (the same set `refresh` uses).
from services.gmail_service import READ_SCOPE, SCOPES, SCOPES_WITH_READ  # noqa: F401

MAX_CLIENT_FILE_BYTES = 64 * 1024


def clients(ctx: AppContext, *, interactive: bool = False):
    """(gmail, sheets). Non-interactive calls never open a browser: a missing sign-in raises AuthRequiredError."""
    if ctx.demo:
        from backend.integrations.demo_google import demo_clients

        return demo_clients(ctx.home)
    from google.auth.exceptions import RefreshError

    from services.gmail_service import AuthRequired, GmailService
    from services.google_sheets_service import GoogleSheetsService

    if not client_configured(ctx)['ok']:
        raise AuthRequiredError('No Google OAuth client is set up yet. Import your credentials.json first.')
    if not interactive and not os.path.isfile(ctx.token_file):
        raise AuthRequiredError('Not signed in to Google yet. Use "Sign in with Google" on the start screen.')
    try:
        gmail = GmailService(ctx.credentials_file, ctx.token_file, scopes=SCOPES_WITH_READ, interactive=interactive)
    except AuthRequired as exc:
        raise AuthRequiredError('The Google sign-in expired or lacks a permission. Sign in again.') from exc
    except RefreshError as exc:
        raise AuthRequiredError('Google refused the saved sign-in (it may have been revoked). Sign in again.') from exc
    return gmail, GoogleSheetsService(gmail.creds)


def client_configured(ctx: AppContext) -> dict:
    """Is there a usable OAuth client file? Never returns any value from it."""
    path = ctx.credentials_file
    if not os.path.isfile(path):
        return {'ok': False, 'reason': 'missing'}
    try:
        problems = check_client_json(_read_small(path))
    except (OSError, ValueError):
        return {'ok': False, 'reason': 'unreadable'}
    return {'ok': not problems, 'reason': problems[0] if problems else None}


def sign_in_state(ctx: AppContext) -> dict:
    """Is there a saved sign-in with every scope the app needs? Reads only the scope list, never a token."""
    if ctx.demo:
        return {'signed_in': True, 'scopes_ok': True, 'demo': True}
    path = ctx.token_file
    if not os.path.isfile(path):
        return {'signed_in': False, 'scopes_ok': False, 'demo': False}
    try:
        granted = set(json.loads(_read_small(path)).get('scopes') or [])
    except (OSError, ValueError, AttributeError):
        return {'signed_in': False, 'scopes_ok': False, 'demo': False}
    return {'signed_in': True, 'scopes_ok': set(SCOPES_WITH_READ) <= granted, 'demo': False}


def check_client_json(text: str) -> list[str]:
    """Problems with an OAuth client file ('Desktop app' client from Google Cloud). Empty list = fine."""
    try:
        data = json.loads(text)
    except ValueError:
        return ['the file is not valid JSON']
    if not isinstance(data, dict):
        return ['the file is not a Google OAuth client file']
    section = data.get('installed')
    if not isinstance(section, dict):
        if isinstance(data.get('web'), dict):
            return ['this is a "Web application" client; create a "Desktop app" OAuth client instead']
        return ['the file is not a Google OAuth client file (no "installed" section)']
    missing = [k for k in ('client_id', 'auth_uri', 'token_uri') if not section.get(k)]
    if missing:
        return [f'the client file lacks {", ".join(missing)}']
    return []


def _read_small(path: str) -> str:
    if os.path.getsize(path) > MAX_CLIENT_FILE_BYTES:
        raise ValueError('file too large')
    with open(path, encoding='utf-8') as f:
        return f.read()
