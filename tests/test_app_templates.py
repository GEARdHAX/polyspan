import hashlib

import pytest

from backend.application import templates
from backend.application.context import AppContext
from backend.application.db import now_iso, open_db
from backend.application.errors import Conflict, NotFound, ValidationFailed
from backend.infrastructure.database import migrate


@pytest.fixture
def conn(tmp_path):
    ctx = AppContext.load({'POLYSPAN_HOME': str(tmp_path)})
    migrate(ctx.db_path)
    db = open_db(ctx.db_path, write=True)
    try:
        yield db
    finally:
        db.close()


def save(conn, name='Welcome', **changes):
    data = {
        'name': name,
        'subject': 'Hello {{name}}',
        'body': 'Welcome to {{company}}',
    }
    data.update(changes)
    return templates.save_template(conn, data)


def test_save_and_list_templates(conn):
    saved = save(conn)
    assert saved['name'] == 'Welcome'
    assert saved['variables'] == ['name', 'company']
    assert saved['used_by'] == 0
    assert templates.get_template(conn, saved['id']) == saved

    listed = templates.list_templates(conn)
    assert len(listed) == 1
    assert listed[0]['id'] == saved['id']
    assert 'body' not in listed[0]


@pytest.mark.parametrize('changes', [
    {'name': ''},
    {'name': '   '},
    {'subject': '{{ invalid name }}'},
    {'body': '{{unfinished'},
])
def test_save_rejects_invalid_templates(conn, changes):
    with pytest.raises(ValidationFailed):
        save(conn, **changes)

    assert templates.list_templates(conn) == []


def test_update_resynchronizes_variables(conn):
    original = save(conn)
    updated = save(
        conn,
        'Updated',
        id=original['id'],
        subject='Hello {{first_name}}',
        body='Welcome',
    )

    assert updated['id'] == original['id']
    assert updated['name'] == 'Updated'
    assert updated['variables'] == ['first_name']
    assert len(templates.list_templates(conn)) == 1


def test_duplicate_name_is_refused(conn):
    original = save(conn)

    with pytest.raises(Conflict):
        save(conn, 'welcome')

    assert templates.get_template(conn, original['id']) == original
    assert len(templates.list_templates(conn)) == 1


def test_rename_to_existing_name_is_refused(conn):
    first = save(conn, 'First')
    second = save(conn, 'Second')

    with pytest.raises(Conflict):
        save(conn, 'FIRST', id=second['id'])

    assert templates.get_template(conn, first['id']) == first
    assert templates.get_template(conn, second['id']) == second


def test_delete_unused_template(conn):
    saved = save(conn)

    assert templates.delete_template(conn, saved['id']) == {
        'deleted': saved['id'],
    }
    assert templates.list_templates(conn) == []
    assert conn.execute(
        'SELECT COUNT(*) FROM template_variables'
    ).fetchone()[0] == 0

    with pytest.raises(NotFound):
        templates.get_template(conn, saved['id'])


def test_delete_template_used_by_campaign_is_refused(conn):
    saved = save(conn)
    stamp = now_iso()

    conn.execute(
        'INSERT INTO campaigns(name, template_id, created_at, updated_at) '
        'VALUES (?, ?, ?, ?)',
        ('Test campaign', saved['id'], stamp, stamp),
    )

    with pytest.raises(Conflict):
        templates.delete_template(conn, saved['id'])

    assert templates.get_template(conn, saved['id'])['used_by'] == 1


@pytest.mark.parametrize('status', ['queued', 'running'])
def test_update_template_used_by_active_job_is_refused(conn, status):
    saved = save(conn)
    stamp = now_iso()

    campaign = conn.execute(
        'INSERT INTO campaigns(name, template_id, created_at, updated_at) '
        'VALUES (?, ?, ?, ?)',
        ('Test campaign', saved['id'], stamp, stamp),
    )

    conn.execute(
        'INSERT INTO jobs(kind, campaign_id, status, created_at, updated_at) '
        'VALUES (?, ?, ?, ?, ?)',
        ('campaign.send', campaign.lastrowid, status, stamp, stamp),
    )

    with pytest.raises(Conflict):
        save(conn, 'Changed', id=saved['id'])

    assert templates.get_template(conn, saved['id'])['name'] == 'Welcome'


def test_preview_reports_missing_values(conn):
    result = templates.preview({
        'subject': 'Hello {{name}}',
        'body': 'Welcome to {{company}}',
        'values': {'name': 'Alex'},
    })

    assert result['ok'] is False
    assert result['missing'] == ['company']
    assert result['subject'] is None
    assert result['body'] is None
    assert templates.list_templates(conn) == []


def test_preview_renders_without_saving(conn):
    result = templates.preview({
        'subject': 'Hello {{name}}',
        'body': 'Welcome to {{company}}',
        'values': {'name': 'Alex', 'company': 'Example'},
    })

    assert result['ok'] is True
    assert result['subject'] == 'Hello Alex'
    assert result['body'] == 'Welcome to Example'
    assert result['missing'] == []
    assert templates.list_templates(conn) == []


def test_import_preserves_existing_templates_and_source_files(conn, tmp_path):
    original = save(conn, 'Existing')
    folder = tmp_path / 'templates'
    folder.mkdir()

    files = {
        'new.txt': 'Welcome {{name}}',
        'new_subject.txt': 'Greetings\n',
        'existing.txt': 'Replacement body',
        'existing_subject.txt': 'Replacement subject',
        'orphan.txt': 'Missing subject file',
    }

    for name, content in files.items():
        (folder / name).write_text(content, encoding='utf-8')

    def hashes():
        return {
            path.name: hashlib.sha256(path.read_bytes()).hexdigest()
            for path in folder.iterdir()
        }

    before = hashes()
    result = templates.import_folder(conn, str(folder))

    assert result['found'] == 3
    assert result['imported'] == ['new']
    assert {item['name'] for item in result['skipped']} == {
        'existing', 'orphan',
    }
    assert templates.get_template(conn, original['id']) == original
    assert hashes() == before

    found = next(
        item for item in templates.list_templates(conn)
        if item['name'] == 'new'
    )
    imported = templates.get_template(conn, found['id'])
    assert imported['subject'] == 'Greetings'
    assert imported['body'] == 'Welcome {{name}}'
    assert imported['variables'] == ['name']


def test_save_rejects_overlong_name(conn):
    with pytest.raises(ValidationFailed):
        save(conn, 'a' * 201)

    assert templates.list_templates(conn) == []


def test_preview_rejects_invalid_syntax(conn):
    result = templates.preview({
        'subject': '{{ invalid name }}',
        'body': 'Welcome',
    })

    assert result['ok'] is False
    assert result['problems']
    assert result['subject'] is None
    assert result['body'] is None
    assert templates.list_templates(conn) == []


def test_import_missing_folder(conn, tmp_path):
    folder = tmp_path / 'missing'
    result = templates.import_folder(conn, str(folder))

    assert result['found'] == 0
    assert result['imported'] == []
    assert result['skipped'] == []
    assert not folder.exists()


def test_import_skips_invalid_template(conn, tmp_path):
    (tmp_path / 'invalid.txt').write_text(
        '{{unfinished', encoding='utf-8'
    )
    (tmp_path / 'invalid_subject.txt').write_text(
        'Welcome', encoding='utf-8'
    )

    result = templates.import_folder(conn, str(tmp_path))

    assert result['found'] == 1
    assert result['imported'] == []
    assert result['skipped'][0]['name'] == 'invalid'
    assert templates.list_templates(conn) == []
