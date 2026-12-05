"""A message template: subject, body, format, signature and variable settings. Pure domain object (no I/O)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Optional

from backend.domain.template_engine import MAX_TEMPLATE_CHARS, RenderResult, check_syntax, extract_variables, render
from backend.domain.template_variable import VariableSpec

CONTENT_FORMATS = ('text', 'html')


@dataclass(frozen=True)
class RenderedMessage:
    ok: bool
    subject: Optional[str]
    body: Optional[str]
    content_format: str
    missing: tuple[str, ...] = ()
    invalid: tuple[str, ...] = ()
    used_defaults: tuple[str, ...] = ()


@dataclass
class Template:
    name: str
    subject: str
    body: str
    content_format: str = 'text'
    signature: str = ''
    description: str = ''
    variables: list[VariableSpec] = field(default_factory=list)  # optional settings; unlisted variables are required

    def detected_variables(self) -> list[str]:
        """Variables found in the subject, body and signature, in order of first appearance."""
        return extract_variables(self.subject, self.body, self.signature)

    def specs(self) -> dict[str, VariableSpec]:
        """A setting for every detected variable (required, no default unless `variables` says otherwise)."""
        configured = {v.name: v for v in self.variables}
        return {name: configured.get(name, VariableSpec(name)) for name in self.detected_variables()}

    def validate(self) -> list[str]:
        """Every problem that makes this template unusable; an empty list means it is valid."""
        errors: list[str] = []
        if not self.name.strip():
            errors.append('the template needs a name')
        if len(self.name) > 200:
            errors.append('the name is longer than 200 characters')
        if not self.subject.strip():
            errors.append('the subject is empty')
        if not self.body.strip():
            errors.append('the body is empty')
        if self.content_format not in CONTENT_FORMATS:
            errors.append(f'content format must be one of {", ".join(CONTENT_FORMATS)}')
        if '\r' in self.subject or '\n' in self.subject:
            errors.append('the subject must be a single line')
        for label, text in (('subject', self.subject), ('body', self.body), ('signature', self.signature)):
            if len(text) > MAX_TEMPLATE_CHARS:
                errors.append(f'the {label} is longer than {MAX_TEMPLATE_CHARS} characters')
                continue
            errors += [f'{label}: {issue.message} (at character {issue.position})' for issue in check_syntax(text)]
        seen: set[str] = set()
        detected = set(self.detected_variables())
        for spec in self.variables:
            errors += spec.problems()
            if spec.name in seen:
                errors.append(f'variable {spec.name!r} is configured twice')
            seen.add(spec.name)
            if spec.name not in detected:
                errors.append(f'variable {spec.name!r} is configured but not used in the template')
        return errors

    def render(self, values: Mapping[str, Any]) -> RenderedMessage:
        """Fill subject, body and signature. Raises TemplateSyntaxError if the template is malformed."""
        html_format = self.content_format == 'html'
        specs = self.specs()
        subject = render(self.subject, values, specs, header=True)
        body = render(self.body, values, specs, html_format=html_format)
        signature = render(self.signature, values, specs, html_format=html_format) if self.signature.strip() else None
        parts: list[RenderResult] = [subject, body] + ([signature] if signature else [])
        missing = _unique(name for p in parts for name in p.missing)
        invalid = _unique(name for p in parts for name in p.invalid)
        defaults = _unique(name for p in parts for name in p.used_defaults)
        if not all(p.ok for p in parts):
            return RenderedMessage(False, None, None, self.content_format, missing, invalid, defaults)
        text = body.text or ''
        if signature and signature.text:
            text = text.rstrip('\n') + ('\n' if html_format else '\n\n') + signature.text
        return RenderedMessage(True, subject.text, text, self.content_format, (), (), defaults)


def _unique(names) -> tuple[str, ...]:
    out: list[str] = []
    for name in names:
        if name not in out:
            out.append(name)
    return tuple(out)
