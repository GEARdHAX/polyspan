"""Test-wide safety rules (loaded by pytest before any test module).

1. Tests never read the developer's real `.env`: POLYSPAN_ENV_FILE points to a file that does not exist and the
   safety/tracking variables are removed from the process, so the code's SAFE DEFAULTS are what get tested.
2. No test can send a real email: `GmailService.send_email` raises unless the test is explicitly marked
   `@pytest.mark.allow_send_email_method` (used only with a FAKE Gmail service object, never real credentials).
"""
import os
import tempfile

import pytest

os.environ['POLYSPAN_ENV_FILE'] = os.path.join(tempfile.gettempdir(), 'polyspan-tests-no-such-env-file')
for _name in list(os.environ):
    if _name in ('DRY_RUN', 'ENABLE_EMAIL_SENDING') or _name.startswith('TRACKING_'):
        del os.environ[_name]


@pytest.fixture(autouse=True)
def _never_send_a_real_email(request, monkeypatch):
    if request.node.get_closest_marker('allow_send_email_method'):
        return
    from services.gmail_service import GmailService

    def blocked(*args, **kwargs):
        raise AssertionError('a test tried to send a real email through GmailService.send_email')

    monkeypatch.setattr(GmailService, 'send_email', blocked)


@pytest.fixture(autouse=True)
def fake_vault(monkeypatch):
    """Even on Windows, never use the developer's credential store."""
    from unittest.mock import Mock
    from services import token_store

    entries = {}
    vault = Mock()
    vault.get_password.side_effect = lambda service, user: entries.get((service, user))
    vault.set_password.side_effect = lambda service, user, value: entries.update({(service, user): value})
    vault.delete_password.side_effect = lambda service, user: entries.pop((service, user))
    monkeypatch.setattr(token_store, '_backend', lambda: vault)
    return vault
