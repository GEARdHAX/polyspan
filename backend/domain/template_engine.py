"""The template rendering engine: `{{variable}}` placeholders, filled safely.

What it will never do: evaluate code. There is no `eval`, `exec`, `str.format`, attribute access, filter or
expression syntax. A placeholder is exactly `{{ name }}` (spaces allowed inside the braces) and nothing else; anything
that looks like more (`{{a.b}}`, `{{a|upper}}`, `{{ 7*7 }}`) is a syntax error, not something that gets executed.

How values are treated:
- Substitution is a single pass over the template text, so a value is inserted literally and is never scanned again.
  A value that itself looks like a placeholder is rejected (it is almost always a data problem).
- `None`, an empty string, whitespace only and NaN all count as "no value" (so a spreadsheet's empty cells behave
  the same everywhere). Other values are converted with `str()` and trimmed.
- In an HTML body every value is HTML-escaped; the template author's own markup is trusted and left alone.
- In an email subject (a header) a value containing a line break is rejected, so it cannot add headers.
- Unicode is preserved exactly (no normalisation). A NUL character in a value is rejected.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from typing import Any, Mapping, Optional, Sequence

from backend.domain.template_variable import VARIABLE_NAME, VariableSpec

MAX_TEMPLATE_CHARS = 200_000
MAX_VALUE_CHARS = 50_000
PLACEHOLDER_RE = re.compile(r'\{\{\s*(' + VARIABLE_NAME + r')\s*\}\}')
# Anything between a pair of braces that could be a placeholder attempt (bounded, no nested braces): used for checking.
ATTEMPT_RE = re.compile(r'\{\{([^{}]{0,200})\}\}')
NAME_ONLY_RE = re.compile(VARIABLE_NAME + r'\Z')


@dataclass(frozen=True)
class SyntaxIssue:
    message: str
    position: int  # character offset in the text


class TemplateSyntaxError(ValueError):
    def __init__(self, issues: Sequence[SyntaxIssue]):
        self.issues = tuple(issues)
        super().__init__('; '.join(f'{i.message} (at character {i.position})' for i in self.issues))


@dataclass(frozen=True)
class RenderResult:
    ok: bool
    text: Optional[str]
    missing: tuple[str, ...] = ()  # required variables that had no usable value
    invalid: tuple[str, ...] = ()  # variables whose value is not allowed in this place
    used_defaults: tuple[str, ...] = ()  # variables filled from their default


def extract_variables(*texts: str) -> list[str]:
    """Variable names in order of first appearance across all the given texts."""
    seen: list[str] = []
    for text in texts:
        for name in PLACEHOLDER_RE.findall(text or ''):
            if name not in seen:
                seen.append(name)
    return seen


def check_syntax(text: str) -> list[SyntaxIssue]:
    """Every problem with the `{{ }}` usage in `text`; an empty list means the text is valid."""
    if len(text) > MAX_TEMPLATE_CHARS:
        return [SyntaxIssue(f'text is longer than {MAX_TEMPLATE_CHARS} characters', 0)]
    issues: list[SyntaxIssue] = []
    covered = [False] * len(text)
    for match in ATTEMPT_RE.finditer(text):
        inner = match.group(1).strip()
        for i in range(match.start(), match.end()):
            covered[i] = True
        if not inner:
            issues.append(SyntaxIssue('empty placeholder {{ }}', match.start()))
        elif not NAME_ONLY_RE.match(inner):
            issues.append(
                SyntaxIssue(
                    f'{inner[:40]!r} is not a valid variable name: use letters, digits and underscores, starting with '
                    'a letter or underscore (no dots, filters, spaces or expressions)',
                    match.start(),
                )
            )
    for token, label in (('{{', "'{{' with no matching '}}'"), ('}}', "'}}' with no matching '{{'")):
        start = text.find(token)
        while start != -1:
            if not covered[start]:
                issues.append(SyntaxIssue(label, start))
            start = text.find(token, start + 1)
    return sorted(issues, key=lambda i: i.position)


def _usable(raw: Any) -> Optional[str]:
    """The trimmed text of a value, or None when it counts as 'no value'."""
    if raw is None or (isinstance(raw, float) and raw != raw):
        return None
    if isinstance(raw, bytes):
        raw = raw.decode('utf-8', 'replace')
    value = str(raw).strip()
    return value or None


def _value_problem(value: str, header: bool) -> Optional[str]:
    if len(value) > MAX_VALUE_CHARS:
        return 'value is too long'
    if '\x00' in value:
        return 'value contains a NUL character'
    if PLACEHOLDER_RE.search(value):
        return 'value contains template syntax'
    if header and ('\r' in value or '\n' in value):
        return 'value contains a line break'
    return None


def render(
    text: str,
    values: Mapping[str, Any],
    specs: Optional[Mapping[str, VariableSpec]] = None,
    *,
    html_format: bool = False,
    header: bool = False,
) -> RenderResult:
    """Fill `text`. Raises TemplateSyntaxError for a malformed template; otherwise returns a RenderResult.

    `html_format=True` escapes values for an HTML body. `header=True` is for the subject line (line breaks refused)."""
    problems = check_syntax(text)
    if problems:
        raise TemplateSyntaxError(problems)
    specs = specs or {}
    resolved: dict[str, str] = {}
    missing: list[str] = []
    invalid: list[str] = []
    defaulted: list[str] = []
    for name in extract_variables(text):
        spec = specs.get(name, VariableSpec(name))
        value = _usable(values.get(name))
        if value is None:
            if spec.default is not None:
                value = spec.default.strip()
                defaulted.append(name)
            elif spec.required:
                missing.append(name)
                continue
            else:
                value = ''
        if value and _value_problem(value, header):
            invalid.append(name)
            continue
        resolved[name] = value
    if missing or invalid:
        return RenderResult(False, None, tuple(missing), tuple(invalid), tuple(defaulted))
    escape = (lambda v: html.escape(v, quote=True)) if html_format else (lambda v: v)
    rendered = PLACEHOLDER_RE.sub(lambda m: escape(resolved[m.group(1)]), text)
    return RenderResult(True, rendered, (), (), tuple(defaulted))
