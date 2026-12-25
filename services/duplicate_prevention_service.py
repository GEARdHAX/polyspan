import os
import json
import tempfile
from services.logger import get_logger
from services.paths import resolve

logger = get_logger(__name__)

class DuplicatePreventionService:
    def __init__(self, tracking_file='logs/tracking.json'):
        self.tracking_file = resolve(tracking_file)
        self.sent = self._load()

    def _load(self):
        if os.path.exists(self.tracking_file):
            with open(self.tracking_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {}

    def _save(self):
        # Write a complete new file first, then swap it in. A crash or a full disk can
        # otherwise truncate the duplicate-send ledger and break every later run.
        directory = os.path.dirname(self.tracking_file) or '.'
        os.makedirs(directory, exist_ok=True)
        fd, temp_path = tempfile.mkstemp(prefix='.tracking-', suffix='.tmp', dir=directory)
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                json.dump(self.sent, f, indent=2)
                f.flush()
                os.fsync(f.fileno())
            os.replace(temp_path, self.tracking_file)
        except BaseException:
            try:
                os.unlink(temp_path)
            except OSError:
                pass
            raise

    def is_sent(self, recipient):
        return recipient in self.sent

    def mark_sent(self, recipient, message_id):
        self.sent[recipient] = message_id
        self._save()
        logger.info(f"Marked {recipient} as sent with message ID {message_id}")
