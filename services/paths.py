"""Where Polyspan keeps its files.

Every file Polyspan reads or writes on its own (env file, Google client and token, templates, `tab_mapping.json`,
`data/`, `logs/`, the run lock) lives in ONE folder, the Polyspan home:

* `POLYSPAN_HOME` set   -> that folder. The desktop app sets it to `%APPDATA%\\Polyspan`.
* `POLYSPAN_HOME` unset -> the project folder (the folder that holds `run.py`), exactly as before.

A relative path in a setting (for example `TRACKING_DB_PATH=data/tracking.db`) is resolved against the home, never
against the current working directory, so a job started by the Task Scheduler or by a desktop shortcut writes to the
same files as a command typed in the project folder.
"""
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def home():
    """Absolute path of the Polyspan home folder (it may not exist yet)."""
    chosen = os.environ.get('POLYSPAN_HOME', '').strip()
    if chosen:
        return os.path.abspath(os.path.expanduser(chosen))
    return str(PROJECT_ROOT)


def resolve(path):
    """`path` unchanged if absolute (or ':memory:' / empty), otherwise joined to the home folder."""
    if path is None or path == '' or path == ':memory:':
        return path
    expanded = os.path.expanduser(str(path))
    if os.path.isabs(expanded):
        return os.path.normpath(expanded)
    return os.path.normpath(os.path.join(home(), expanded))


def ensure_parent(path):
    """Create the folder that will hold `path`."""
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    return path
