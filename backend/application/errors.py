"""Errors with a stable code. The code is what the desktop app reacts to; the message is shown to the user.

Messages must never contain a token, a client secret or the value of an env setting.
"""

from __future__ import annotations

from typing import Any, Optional


class AppError(Exception):
    code = 'INTERNAL'

    def __init__(self, message: str, data: Optional[dict[str, Any]] = None):
        super().__init__(message)
        self.message = message
        self.data = data or {}


class ValidationFailed(AppError):
    code = 'VALIDATION_FAILED'


class NotFound(AppError):
    code = 'NOT_FOUND'


class Conflict(AppError):
    code = 'CONFLICT'


class Busy(AppError):
    code = 'BUSY'


class AuthRequiredError(AppError):
    code = 'AUTH_REQUIRED'


class SendingLocked(AppError):
    code = 'SENDING_LOCKED'


class NotReady(AppError):
    """The database does not exist yet or needs an upgrade."""

    code = 'NOT_READY'


class RefreshFailed(AppError):
    """The pre-send refresh did not complete; nothing was sent."""

    code = 'REFRESH_FAILED'
