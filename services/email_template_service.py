import csv
import json
import os
import re
from services.logger import get_logger

logger = get_logger(__name__)

class EmailTemplateService:
    # The sample templates in templates/examples/ contain text like [Your Name]; they must never be sent as they are.
    EXAMPLE_MARKER = '[Your '

    def __init__(self, templates_dir='templates'):
        self.templates_dir = templates_dir
        self.cache = {}

    def load_template(self, name, kind='html'):
        path = os.path.join(self.templates_dir, f"{name}.{kind}")
        if not os.path.exists(path):
            logger.error(f"Template not found: {path}")
            raise FileNotFoundError(
                f"Template not found: {path}. Copy the sample from templates/examples/ into {self.templates_dir}/ "
                f"and edit it with your own wording.")
        with open(path, 'r', encoding='utf-8') as f:
            return f.read()

    def find_unedited(self):
        """Names of template files that still contain the sample marker (e.g. '[Your Name]')."""
        if not os.path.isdir(self.templates_dir):
            return []
        found = []
        for name in sorted(os.listdir(self.templates_dir)):
            path = os.path.join(self.templates_dir, name)
            if name.endswith('.txt') and os.path.isfile(path):
                with open(path, encoding='utf-8') as f:
                    if self.EXAMPLE_MARKER in f.read():
                        found.append(name)
        return found

    def send_problems(self, names=()):
        """Reasons a real send must not start; an empty list means the templates are ready.

        `names` are the template names mapped in tab_mapping.json. Each needs `<name>.txt` and `<name>_subject.txt`.
        Checking all of them up front means a missing file can never stop a run halfway, after earlier tabs have
        already been sent. Any template that still contains sample text (see find_unedited) also blocks.
        """
        problems = []
        missing = []
        for name in dict.fromkeys(names):
            if not name:
                problems.append("a tab in tab_mapping.json has no template name")
                continue
            for filename in (f"{name}.txt", f"{name}_subject.txt"):
                if not os.path.isfile(os.path.join(self.templates_dir, filename)):
                    missing.append(filename)
        if missing:
            problems.append(f"these templates are missing: {', '.join(missing)}")
        unedited = self.find_unedited()
        if unedited:
            problems.append(f"these templates still contain sample text ([Your ...]): {', '.join(unedited)}")
        return problems

    def render(self, template, context):
        missing = []
        for key, value in context.items():
            if value is None or value == '':
                missing.append(key)
        if missing:
            logger.warning(f"Missing values for placeholders: {missing}")
            return None, missing

        rendered = template
        for key, value in context.items():
            rendered = rendered.replace(f"{{{{{key}}}}}", str(value))
        return rendered, None

    def validate_recipient(self, email):
        pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        return bool(re.match(pattern, email))

    PLACEHOLDER_RE = re.compile(r"\{\{\s*([^{}]+?)\s*\}\}")

    @classmethod
    def placeholders(cls, text):
        """Placeholder names in order of first appearance."""
        seen = []
        for name in cls.PLACEHOLDER_RE.findall(text):
            if name not in seen:
                seen.append(name)
        return seen

    @classmethod
    def render_strict(cls, text, values):
        """Substitute every {{placeholder}} verbatim (no other text is touched).

        Returns (rendered, missing). `missing` lists placeholders with no value
        or a blank value; in that case rendered is None.
        """
        names = cls.placeholders(text)
        missing = [n for n in names if not str(values.get(n, "")).strip()]
        if missing:
            return None, missing
        rendered = cls.PLACEHOLDER_RE.sub(lambda m: str(values[m.group(1)]).strip(), text)
        leftover = cls.placeholders(rendered)
        if leftover:  # a cell value itself contained {{...}}
            return None, leftover
        return rendered, None

    @staticmethod
    def load_render_data(path):
        """Load placeholder values from a JSON object file or a single-row CSV file."""
        if path.lower().endswith('.csv'):
            with open(path, 'r', encoding='utf-8-sig', newline='') as f:
                reader = csv.DictReader(f)
                if not reader.fieldnames:
                    raise ValueError("CSV data file has no header row")
                rows = list(reader)
            if len(rows) != 1:
                raise ValueError(f"CSV data file must contain one row (found {len(rows)})")
            row = rows[0]
            if None in row:
                raise ValueError("CSV data row has extra columns without headers")
            return {k: ('' if v is None else v) for k, v in row.items()}

        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        if not isinstance(data, dict):
            raise ValueError("JSON data file must contain an object mapping placeholders to values")
        values = {}
        for key, value in data.items():
            if isinstance(value, (dict, list)):
                raise ValueError(f"placeholder {key!r} must map to a scalar value")
            values[str(key)] = '' if value is None else value
        return values

    def template_names(self):
        """Return sorted base template names found in templates_dir."""
        if not os.path.isdir(self.templates_dir):
            return []
        return [
            filename[:-4]
            for filename in sorted(os.listdir(self.templates_dir))
            if filename.endswith('.txt')
            and not filename.endswith('_subject.txt')
            and os.path.isfile(os.path.join(self.templates_dir, filename))
        ]

    def render_pair(self, name, values):
        """Render `<name>_subject.txt` and `<name>.txt` using render_strict."""
        if not name or '/' in name or '\\' in name or name in ('.', '..'):
            raise ValueError(f"invalid template name: {name!r}")
        subject_text = self.load_template(f"{name}_subject", 'txt')
        body_text = self.load_template(name, 'txt')
        subject, miss_subject = self.render_strict(subject_text, values)
        body, miss_body = self.render_strict(body_text, values)
        missing = list(dict.fromkeys((miss_subject or []) + (miss_body or [])))
        return {'template': name, 'subject': subject, 'body': body, 'missing': missing}
