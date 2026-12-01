"""Choose and load the environment file.

By default the project's `.env` is used (found by walking up from this folder, as before). Set the
environment variable POLYSPAN_ENV_FILE to use a different file, for example `.env.dev` (a development
configuration with sending and tracking off; see `.env.dev.example`). A relative path is resolved against
the project folder. Variables already set in the process are never overridden by a file.
"""
import os
from pathlib import Path

from dotenv import find_dotenv, load_dotenv

ROOT = Path(__file__).resolve().parent.parent


def env_file():
    """Path of the env file to load, or '' if there is none."""
    chosen = os.getenv('POLYSPAN_ENV_FILE')
    if chosen:
        path = Path(chosen)
        return str(path if path.is_absolute() else ROOT / path)
    return find_dotenv()


def load_env():
    path = env_file()
    if path and os.path.isfile(path):
        load_dotenv(path)
        return path
    return ''
