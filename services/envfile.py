"""Choose and load the environment file.

Order:
1. `POLYSPAN_ENV_FILE`, if set (a relative path is resolved against the Polyspan home, see `services/paths.py`).
2. `<POLYSPAN_HOME>/.env`, if `POLYSPAN_HOME` is set (the desktop app always sets it).
3. Otherwise the project's `.env`, found by walking up from this folder, as before.

Variables already set in the process are never overridden by a file.
"""
import os

from dotenv import find_dotenv, load_dotenv

from services.paths import PROJECT_ROOT, home, resolve

ROOT = PROJECT_ROOT


def env_file():
    """Path of the env file to load, or '' if there is none."""
    chosen = os.getenv('POLYSPAN_ENV_FILE')
    if chosen:
        return resolve(chosen)
    if os.environ.get('POLYSPAN_HOME', '').strip():
        return os.path.join(home(), '.env')
    return find_dotenv()


def load_env():
    path = env_file()
    if path and os.path.isfile(path):
        load_dotenv(path)
        return path
    return ''
