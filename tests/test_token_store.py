"""Only simulated OAuth and an in-memory vault. No network or Windows session."""
import json
import sys
import traceback
from unittest.mock import Mock

import pytest
from google.oauth2.credentials import Credentials

import main
from backend.application.context import AppContext
from backend.integrations.google import sign_in_state
from services import gmail_service, token_store
from services.google_scopes import SCOPES_WITH_READ

SECRET = 'fixture-refresh-' + 'x' * 480


def credentials(token=SECRET):
    return Credentials('access-only', refresh_token=token, client_id='1234567890.apps.googleusercontent.com',
                       client_secret='client-only', scopes=SCOPES_WITH_READ, account='test@example.invalid')


def test_minimal_utf16_record_and_profile_isolation(tmp_path, fake_vault):
    path = tmp_path / 'token.json'
    token_store.save(path, credentials())
    raw = fake_vault.set_password.call_args.args[2]
    assert len(raw.encode('utf-16-le')) <= 2560
    assert json.loads(raw) == dict(refresh_token=SECRET, client_id=credentials().client_id,
                                   scopes=SCOPES_WITH_READ, account='test@example.invalid')
    assert token_store.load(tmp_path / 'other.json') is None
    assert not path.exists()


def test_size_limit_counts_utf16_code_units(tmp_path, fake_vault):
    path = tmp_path / 'token.json'
    token_store.save(path, credentials('a'))
    size = len(fake_vault.set_password.call_args.args[2].encode('utf-16-le'))
    exact = 'a' * (1 + (2560 - size) // 2)
    token_store.save(path, credentials(exact))
    with pytest.raises(token_store.StorageError, match='size limit'):
        token_store.save(path, credentials(exact[:-1] + '😀'))
    assert token_store.load(path)['refresh_token'] == exact


@pytest.mark.parametrize('operation', ['read', 'write', 'delete', 'verify', 'refresh'])
def test_secret_errors_are_safe(operation, tmp_path, fake_vault, caplog, capsys, monkeypatch):
    path = tmp_path / 'token.json'
    token_store.save(path, credentials())
    failure = RuntimeError(SECRET)
    with pytest.raises((token_store.StorageError, gmail_service.AuthRequired)) as error:
        if operation == 'read':
            fake_vault.get_password.side_effect = failure
            token_store.load(path)
        elif operation == 'write':
            fake_vault.set_password.side_effect = failure
            token_store.save(path, credentials())
        elif operation == 'delete':
            fake_vault.delete_password.side_effect = failure
            token_store.delete(path)
        elif operation == 'verify':
            fake_vault.get_password.side_effect = lambda *_: 'wrong'
            token_store.save(path, credentials())
        else:
            client = tmp_path / 'credentials.json'
            client.write_text(json.dumps({'installed': {'client_id': credentials().client_id,
                                                        'client_secret': 'client-only'}}))
            monkeypatch.setattr(Credentials, 'refresh', Mock(side_effect=failure))
            gmail_service.GmailService(client, path, interactive=False)
    out, err = capsys.readouterr()
    assert SECRET not in out + err + caplog.text + ''.join(traceback.format_exception(error.value))


def test_headless_refresh_desktop_status_and_cli_sign_out(tmp_path, monkeypatch, capsys):
    ctx = AppContext(str(tmp_path), '', {})
    client = tmp_path / 'credentials.json'
    client.write_text(json.dumps({'installed': {'client_id': credentials().client_id, 'client_secret': 'client-only'}}))
    token_store.save(ctx.token_file, credentials())
    monkeypatch.setattr(gmail_service, 'build', Mock())
    flow = Mock()
    monkeypatch.setattr(gmail_service, 'InstalledAppFlow', flow)

    def refresh(creds, request):
        assert creds.token is None and creds.refresh_token == SECRET
        assert creds.client_secret == 'client-only'
        creds._refresh_token = 'rotated'

    monkeypatch.setattr(Credentials, 'refresh', refresh)
    gmail_service.GmailService(client, ctx.token_file, scopes=SCOPES_WITH_READ, interactive=False)
    flow.from_client_secrets_file.assert_not_called()
    assert token_store.load(ctx.token_file)['refresh_token'] == 'rotated'
    assert sign_in_state(ctx) == {'signed_in': True, 'scopes_ok': True, 'demo': False}
    monkeypatch.setattr(main, 'GMAIL_TOKEN_FILE', ctx.token_file)
    monkeypatch.setattr(sys, 'argv', ['run.py', 'sign-out'])
    main.main()
    main.main()
    assert not sign_in_state(ctx)['signed_in']
    assert 'rotated' not in capsys.readouterr().out


def test_legacy_file_is_never_used_or_overwritten(tmp_path, monkeypatch):
    path = tmp_path / 'token.json'
    path.write_text(SECRET)
    flow = Mock()
    flow.from_client_secrets_file.return_value.run_local_server.return_value = credentials()
    monkeypatch.setattr(gmail_service, 'InstalledAppFlow', flow)
    monkeypatch.setattr(gmail_service, 'build', Mock())
    with pytest.raises(gmail_service.AuthRequired):
        gmail_service.GmailService('unused', path, interactive=False)
    flow.from_client_secrets_file.assert_not_called()
    gmail_service.GmailService('unused', path)
    assert token_store.load(path)['refresh_token'] == SECRET
    token_store.delete(path)
    assert path.read_text() == SECRET


@pytest.mark.parametrize('mode', ['tabs', 'refresh'])
def test_cli_uses_saved_sign_in_without_desktop(mode, tmp_path, monkeypatch, capsys):
    client = tmp_path / 'credentials.json'
    client.write_text(json.dumps({'installed': {'client_id': credentials().client_id, 'client_secret': 'client-only'}}))
    path = tmp_path / 'token.json'
    token_store.save(path, credentials())
    monkeypatch.setattr(main, 'GOOGLE_CREDENTIALS_FILE', str(client))
    monkeypatch.setattr(main, 'GMAIL_TOKEN_FILE', str(path))
    monkeypatch.setattr(main, 'LOCK_PATH', str(tmp_path / 'job.lock'))
    log = tmp_path / 'refresh.log'
    monkeypatch.setattr(main, 'REFRESH_LOG', str(log))
    monkeypatch.setattr(main, 'build_store', lambda: (Mock(), Mock()))
    monkeypatch.setattr(sys, 'argv', ['run.py', mode])
    monkeypatch.setattr(gmail_service, 'build', Mock())
    flow = Mock()
    monkeypatch.setattr(gmail_service, 'InstalledAppFlow', flow)
    sheets = Mock()
    sheets.return_value.list_tabs.return_value = []
    monkeypatch.setattr('services.google_sheets_service.GoogleSheetsService', sheets)
    monkeypatch.setattr('services.outreach_service.load_mapping', Mock())
    monkeypatch.setattr('services.status_sync.SheetStatusWriter', Mock())
    monkeypatch.setattr('services.refresh.refresh', Mock(return_value={
        'events': {}, 'new_events': {}, 'sheet_writes': 0, 'unresolved': {},
        'mode': 'quick', 'scanned': 0, 'skipped': 0,
    }))
    refresh = Mock()
    monkeypatch.setattr(Credentials, 'refresh', refresh)
    if mode == 'refresh':
        with pytest.raises(SystemExit) as exit_code:
            main.main()
        assert exit_code.value.code == 0
        assert SECRET not in log.read_text()
    else:
        main.main()
    refresh.assert_called_once()
    assert sheets.call_args.args[0].refresh_token == SECRET
    flow.from_client_secrets_file.assert_not_called()
    out, err = capsys.readouterr()
    assert SECRET not in out + err
    assert not path.exists()
