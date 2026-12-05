"""Where the files are and which settings apply, read FRESH every time.

The desktop backend is a long-running process. If it relied on `config.py` (which reads the env file once, at import),
a user who closes the safety locks in the env file while the app is open would still be treated as "sending allowed".
`AppContext.load()` therefore re-reads the env file on every call. Values set in the process environment win over the
file, exactly like `load_dotenv` (which never overrides an existing variable).
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Mapping, Optional

from dotenv import dotenv_values


DEMO_MARKER = '.polyspan-demo'


def _bool(value: Optional[str], default: bool) -> bool:
    if value is None or value == '':
        return default
    return str(value).strip().lower() == 'true'


@dataclass(frozen=True)
class AppContext:
    home: str
    env_file: str
    env: Mapping[str, str] = field(repr=False)

    @classmethod
    def load(cls, process_env: Optional[Mapping[str, str]] = None) -> 'AppContext':
        """Settings = env file values, overridden by `process_env` (default: this process's environment)."""
        base = dict(os.environ if process_env is None else process_env)
        home = _home(base)
        env_file = _env_file(base, home)
        merged: dict[str, str] = {}
        if env_file and os.path.isfile(env_file):
            merged.update({k: v for k, v in dotenv_values(env_file).items() if v is not None})
        merged.update(base)
        return cls(home=home, env_file=env_file, env=merged)

    # -- files ----------------------------------------------------------------------------------------------------
    def path(self, relative: str) -> str:
        p = os.path.expanduser(relative)
        return os.path.normpath(p if os.path.isabs(p) else os.path.join(self.home, p))

    @property
    def db_path(self) -> str:
        return self.path(self.env.get('TRACKING_DB_PATH') or os.path.join('data', 'tracking.db'))

    @property
    def lock_path(self) -> str:
        return self.path(os.path.join('data', 'polyspan.lock'))

    @property
    def credentials_file(self) -> str:
        return self.path(self.env.get('GOOGLE_CREDENTIALS_FILE') or 'credentials.json')

    @property
    def token_file(self) -> str:
        return self.path(self.env.get('GMAIL_TOKEN_FILE') or 'token.json')

    @property
    def templates_dir(self) -> str:
        return self.path(self.env.get('TEMPLATES_DIR') or 'templates')

    @property
    def resume_path(self) -> str:
        return self.path(self.env.get('RESUME_PATH') or os.path.join('assets', 'resume.pdf'))

    @property
    def logs_dir(self) -> str:
        return self.path('logs')

    @property
    def demo(self) -> bool:
        """A demo home (made by `python -m backend.demo create`) uses a simulated Google; nothing can be sent."""
        return os.path.isfile(os.path.join(self.home, DEMO_MARKER))

    # -- safety locks: read-only here; only the user changes them, in the env file ---------------------------------
    @property
    def dry_run(self) -> bool:
        return _bool(self.env.get('DRY_RUN'), True)

    @property
    def sending_enabled(self) -> bool:
        return _bool(self.env.get('ENABLE_EMAIL_SENDING'), False)

    @property
    def locks_open(self) -> bool:
        return (not self.dry_run) and self.sending_enabled

    def tracking(self):
        """TrackingSettings for this context (raises ValueError on an unsafe tracking configuration)."""
        from services.tracking_settings import load_settings

        return load_settings(env=dict(self.env))


def _home(env: Mapping[str, str]) -> str:
    chosen = (env.get('POLYSPAN_HOME') or '').strip()
    if chosen:
        return os.path.abspath(os.path.expanduser(chosen))
    from services.paths import PROJECT_ROOT

    return str(PROJECT_ROOT)


def _env_file(env: Mapping[str, str], home: str) -> str:
    chosen = env.get('POLYSPAN_ENV_FILE')
    if chosen:
        p = os.path.expanduser(chosen)
        return os.path.normpath(p if os.path.isabs(p) else os.path.join(home, p))
    return os.path.join(home, '.env')

