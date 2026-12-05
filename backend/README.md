# `backend/` — campaign engine (work in progress)

New layers built **next to** the legacy `services/` package. Nothing in `services/` is changed by this package, and
nothing here can send email. Plan and task list: [docs/design/campaign-engine.md](../docs/design/campaign-engine.md).

```
backend/
  domain/           template.py, template_engine.py, template_variable.py   (pure Python, no I/O)
  infrastructure/
    database/       connection.py, migrations.py                            (SQLite)
    migrations/     0001_baseline.sql, 0002_campaign_engine.sql             (numbered, additive SQL)
  cli.py            `python run.py db status|migrate`
```

## Database migrations

```bash
python run.py db status              # read-only: version, pending migrations
python run.py db migrate             # preview
python run.py db migrate --apply     # back up (existing database), then apply
```

- A database is brought to the latest version by numbered SQL files. Each runs in its own transaction, is recorded with a
  checksum in `schema_migrations`, and is rolled back completely if it fails.
- An existing database is copied to `<db>.bak-v<version>-<time>` first; if the copy fails nothing is migrated.
- A database from a newer Polyspan, an edited already-applied migration, or a gap in the history is refused.
- **Never edit a migration that has been released.** Add a new numbered file (`0003_short_name.sql`). Only add things:
  new tables, new nullable columns, new indexes. Do not delete or rewrite existing data.
- Migration 1 is a frozen copy of the legacy schema; a test fails if `services/tracking_store.py`'s schema changes without a
  matching new migration. The legacy sender does not call the migrations yet, so normal runs do not migrate.
- Existing duplicate-send keys (`tab|email`) are kept: `messages.send_key` stays unique and is untouched.

## Template syntax

```
Subject:  Application for {{role}} at {{company}}
Body:     Hi {{first_name}}, ...
```

- A placeholder is `{{ name }}`: letters, digits and underscores, not starting with a digit, up to 128 characters.
  Anything else inside double braces (`{{a.b}}`, `{{a|upper}}`, `{{ 7*7 }}`) is a **syntax error**; it is never evaluated.
- Single braces are ordinary text. A stray `{{` or `}}` is an error. (A literal `{{` cannot be written yet; for HTML
  templates avoid adjacent `}}` in inline CSS.)
- A value that is `None`, empty, whitespace or NaN is "missing". Per variable you can mark it optional and/or give it a
  default; the template text itself never contains defaults.
- Values are trimmed, inserted once (never re-scanned), and rejected if they look like a placeholder or contain NUL.
- HTML templates escape every value; the template author's own markup is trusted. Subjects reject values with line breaks.
- Unicode is preserved exactly.

```python
from backend.domain.template import Template
from backend.domain.template_variable import VariableSpec

t = Template(
    name='Intro',
    subject='Hello {{first_name}}',
    body='Hi {{first_name}} at {{company}}',
    variables=[VariableSpec('company', required=False, default='your company')],
)
t.validate()  # [] when valid
message = t.render({'first_name': 'Ada'})  # message.ok, .subject, .body, .missing, .invalid
```

## Tests

`python -m pytest tests/test_backend_migrations.py tests/test_backend_template_engine.py`
