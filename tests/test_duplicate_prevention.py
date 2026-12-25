"""The duplicate-send ledger must survive a crash while it is being rewritten."""
import json
import os
import tempfile
import unittest
from unittest import mock

from services.duplicate_prevention_service import DuplicatePreventionService


class AtomicSaveTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.path = os.path.join(self.dir, 'tracking.json')
        self.service = DuplicatePreventionService(self.path)

    def read(self):
        with open(self.path, encoding='utf-8') as f:
            return f.read()

    def test_a_failed_write_leaves_the_previous_ledger_readable(self):
        self.service.mark_sent('T|one@x.com', 'm1')
        before = self.read()

        def fail_after_partial_write(obj, f, **kwargs):
            f.write('{"T|two@x.com":')   # simulate the file being cut off mid-write
            raise OSError('disk full')

        with mock.patch('services.duplicate_prevention_service.json.dump', side_effect=fail_after_partial_write):
            with self.assertRaises(OSError):
                self.service.mark_sent('T|two@x.com', 'm2')

        self.assertEqual(self.read(), before)
        self.assertEqual(DuplicatePreventionService(self.path).sent, {'T|one@x.com': 'm1'})

    def test_the_live_ledger_is_unchanged_while_the_new_one_is_written(self):
        self.service.mark_sent('T|one@x.com', 'm1')
        before = self.read()
        seen = []
        real_dump = json.dump

        def watch(obj, f, **kwargs):
            seen.append(self.read())
            return real_dump(obj, f, **kwargs)

        with mock.patch('services.duplicate_prevention_service.json.dump', side_effect=watch):
            self.service.mark_sent('T|two@x.com', 'm2')

        self.assertEqual(seen, [before])
        self.assertEqual(DuplicatePreventionService(self.path).sent,
                         {'T|one@x.com': 'm1', 'T|two@x.com': 'm2'})

    def test_no_temporary_file_is_left_behind(self):
        self.service.mark_sent('T|one@x.com', 'm1')
        self.assertEqual(os.listdir(self.dir), ['tracking.json'])


if __name__ == '__main__':
    unittest.main()
