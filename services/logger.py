"""Application log: `<POLYSPAN_HOME>/logs/execution.log` plus stderr.

The folder is created when the first logger is requested, not when this module is imported, and the file
location follows the Polyspan home (services/paths.py) rather than the working directory.
"""
import logging
import os

from services.paths import home

FORMAT = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
_configured = False


def log_dir():
    return os.path.join(home(), 'logs')


def _configure():
    global _configured
    if _configured:
        return
    _configured = True
    handlers = [logging.StreamHandler()]   # stderr: never stdout (the desktop protocol owns stdout)
    try:
        os.makedirs(log_dir(), exist_ok=True)
        # Not size-limited yet and addresses are not masked: that is starter issue 06.
        handlers.append(logging.FileHandler(os.path.join(log_dir(), 'execution.log'), encoding='utf-8'))
    except OSError:
        pass   # a read-only location must not stop the program; stderr still gets everything
    logging.basicConfig(level=logging.INFO, format=FORMAT, handlers=handlers)


def get_logger(name):
    _configure()
    return logging.getLogger(name)
