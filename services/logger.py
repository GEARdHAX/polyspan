"""Application log: `<POLYSPAN_HOME>/logs/execution.log` plus stderr.

The folder is created when the first logger is requested, not when this module is imported, and the file
location follows the Polyspan home (services/paths.py) rather than the working directory.
"""
import logging
import os
from logging.handlers import RotatingFileHandler

from services.paths import home

FORMAT = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
_configured = False


def log_dir():
    return os.path.join(home(), 'logs')


def mask_email(email):
    """Hide the local part of an email address in log messages."""
    local, _, domain = email.partition('@')
    if not local or not domain or '@' in domain or any(c.isspace() for c in email):
        return '***'
    return f"{local[:1]}***@{domain}"


def _configure():
    global _configured
    if _configured:
        return
    _configured = True

    handlers = [logging.StreamHandler()]
    try:
        os.makedirs(log_dir(), exist_ok=True)
        handlers.append(
            RotatingFileHandler(
                os.path.join(log_dir(), 'execution.log'),
                maxBytes=1_048_576,
                backupCount=3,
                encoding='utf-8',
            )
        )
    except OSError:
        pass   # Keep stderr available if the log directory is read-only.

    logging.basicConfig(level=logging.INFO, format=FORMAT, handlers=handlers)


def get_logger(name):
    _configure()
    return logging.getLogger(name)
