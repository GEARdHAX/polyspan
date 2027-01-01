import logging
from logging.handlers import RotatingFileHandler
from unittest.mock import Mock

from services import logger
from services.duplicate_prevention_service import DuplicatePreventionService
from services.outreach_service import OutreachService


def test_execution_log_rotates(tmp_path, monkeypatch):
    monkeypatch.setenv('POLYSPAN_HOME', str(tmp_path))
    monkeypatch.setattr(logger, '_configured', False)
    configure = Mock()
    monkeypatch.setattr(logging, 'basicConfig', configure)
    logger.get_logger('test')
    handlers = configure.call_args.kwargs['handlers']
    try:
        file_handler = next(h for h in handlers if isinstance(h, logging.FileHandler))
        assert isinstance(file_handler, RotatingFileHandler)
        assert file_handler.maxBytes == 1_048_576
        assert file_handler.backupCount == 3
        assert (tmp_path / 'logs' / 'execution.log').exists()
    finally:
        for handler in handlers:
            handler.close()


def test_process_tab_masks_only_logged_recipients(caplog):
    sheets = Mock()
    sheets.get_tab_values.return_value = [
        ['Email', 'Status'],
        ['alex@example.com', 'BOUNCED'],
        ['invalid input', ''],
        ['blocked@example.org', ''],
    ]
    templates = Mock()
    templates.load_template.return_value = 'Hello'
    templates.placeholders.return_value = []
    cfg = {'header_row': 1, 'merge_status_header': 'Status',
           'tabs': {'Test': {'email_header': 'Email', 'template': 'sample'}}}
    service = OutreachService(sheets, None, templates, None, None, cfg, 'sheet')
    service._blocked = {'blocked@example.org': 'RESPONDED'}
    results = service.process_tab('Test')

    assert [r['status'] for r in results] == ['FLAG_BOUNCED', 'SKIP_INVALID_EMAIL', 'SKIP_REPLIED_ELSEWHERE']
    assert 'a***@example.com' in caplog.text
    assert 'b***@example.org' in caplog.text
    assert 'invalid recipient' in caplog.text
    for result, row in zip(results, sheets.get_tab_values.return_value[1:]):
        assert result['to'] == row[0]
        assert row[0] not in caplog.text


def test_sent_key_is_stored_but_not_logged(tmp_path, caplog):
    ledger = DuplicatePreventionService(str(tmp_path / 'ledger.json'))
    key = 'Test|alex@example.com|resend2'
    with caplog.at_level(logging.INFO):
        ledger.mark_sent(key, 'm1')
    assert ledger.is_sent(key)
    assert 'alex@example.com' not in caplog.text
