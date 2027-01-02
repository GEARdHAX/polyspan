"""Google refresh credentials scoped to the configured Polyspan token location.

The path identifies the profile only. Never open it or fall back to a file.
"""
import hashlib
import json
import os

MAX_BYTES = 2560
_USER = 'google'


class StorageError(RuntimeError):
    """Safe for display. Backend errors may contain the secret itself."""


def _backend():
    # Bypass automatic backend selection (including third-party plaintext backends).
    from keyring.backends.Windows import WinVaultKeyring

    return WinVaultKeyring()


def _service(path):
    location = os.path.normcase(os.path.abspath(path))
    return 'Polyspan/Google/' + hashlib.sha256(os.fsencode(location)).hexdigest()


def _validate(data):
    if (not isinstance(data, dict) or set(data) != {'refresh_token', 'client_id', 'scopes', 'account'}
            or not all(isinstance(data[k], str) and data[k] for k in ('refresh_token', 'client_id'))
            or not isinstance(data['account'], str)
            or not isinstance(data['scopes'], list) or not data['scopes']
            or not all(isinstance(s, str) and s for s in data['scopes'])):
        raise StorageError('Incomplete Google sign-in. Sign in again.')


def load(path):
    try:
        raw = _backend().get_password(_service(path), _USER)
        if raw is None:
            return None
        data = json.loads(raw)
    except Exception:
        raise StorageError('Cannot read Google sign-in from Windows Credential Manager.') from None
    _validate(data)
    return data


def save(path, credentials):
    data = dict(refresh_token=credentials.refresh_token, client_id=credentials.client_id,
                scopes=credentials.granted_scopes or credentials.scopes, account=credentials.account or '')
    _validate(data)
    raw = json.dumps(data, ensure_ascii=False, separators=(',', ':'))
    if len(raw.encode('utf-16-le')) > MAX_BYTES:
        raise StorageError('Google sign-in exceeds the Windows Credential Manager size limit.')
    try:
        vault = _backend()
        target = _service(path)
        vault.set_password(target, _USER, raw)
        if vault.get_password(target, _USER) == raw:
            return
    except Exception:
        pass
    raise StorageError('Cannot save or verify Google sign-in in Windows Credential Manager.')


def delete(path):
    try:
        vault = _backend()
        target = _service(path)
        if vault.get_password(target, _USER) is not None:
            vault.delete_password(target, _USER)
    except Exception:
        raise StorageError('Cannot remove Google sign-in from Windows Credential Manager.') from None
