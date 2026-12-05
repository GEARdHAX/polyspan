"""A template variable: its name and how a missing value is handled."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Optional

# One grammar for every variable name. ASCII letters, digits and underscores, not starting with a digit.
# The four sample templates satisfy it, including their long names (up to 88 characters), hence the 128 limit.
VARIABLE_NAME = r'[A-Za-z_][A-Za-z0-9_]{0,127}'
NAME_RE = re.compile(VARIABLE_NAME + r'\Z')


@dataclass(frozen=True)
class VariableSpec:
    """`required=True` and no default: a missing or blank value stops that email.
    `required=False`: a missing value becomes the default, or an empty string if there is none.
    A default also satisfies a required variable."""

    name: str
    required: bool = True
    default: Optional[str] = None

    def problems(self) -> list[str]:
        found = []
        if not NAME_RE.match(self.name):
            found.append(
                f'invalid variable name {self.name!r}: use letters, digits and underscores, '
                'starting with a letter or underscore (at most 128 characters)'
            )
        if self.default is not None and not isinstance(self.default, str):
            found.append(f'default for {self.name!r} must be text')
        return found
