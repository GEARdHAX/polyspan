"""Quick scan: the refresh skips finished/old emails so it takes seconds, not minutes. Fake Gmail only."""
import unittest
from datetime import timedelta

from services.event_ingest import RECENT_DAYS, full_scan_due, ingest_all
from services.refresh import refresh
from tests.test_ingest_classification import FakeGmail3, msg
from tests.test_tracking_core import Clock, make_store, send
from tests.test_tracking_integration import FakeSheetsRW, tab_data, writer_for
from services.tracking_settings import TrackingSettings


class CountingGmail(FakeGmail3):
    def __init__(self, **kw):
        super().__init__(**kw)
        self.fetched = []

    def get_thread_messages(self, thread_id):
        self.fetched.append(thread_id)
        return super().get_thread_messages(thread_id)


class QuickScanTests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.store = make_store(self.clock)
        self.old = send(self.store, key='T|old@x.com', tab='T', row=2, to='old@x.com', gid='g1', tid='thr-old')
        self.clock.t += timedelta(days=RECENT_DAYS + 1)           # the first email is now "old"
        self.bounced = send(self.store, key='T|bnc@x.com', tab='T', row=3, to='bnc@x.com', gid='g2', tid='thr-bnc')
        self.replied = send(self.store, key='T|rep@x.com', tab='T', row=4, to='rep@x.com', gid='g3', tid='thr-rep')
        self.fresh = send(self.store, key='T|new@x.com', tab='T', row=5, to='new@x.com', gid='g4', tid='thr-new')
        self.store.add_event(self.bounced['id'], 'bounce', self.clock.t, 'n1', {}, 'bounce:n1:bnc@x.com')
        self.store.add_event(self.replied['id'], 'reply', self.clock.t, 'r1', {}, 'reply:r1')

    def test_full_scan_checks_every_thread(self):
        gmail = CountingGmail()
        out = ingest_all(self.store, gmail, apply=True)
        self.assertEqual((out['scanned'], out['skipped']), (4, 0))
        self.assertEqual(sorted(gmail.fetched), ['thr-bnc', 'thr-new', 'thr-old', 'thr-rep'])

    def test_quick_scan_skips_finished_and_old_emails(self):
        gmail = CountingGmail()
        out = ingest_all(self.store, gmail, apply=True, quick=True)
        self.assertEqual(gmail.fetched, ['thr-new'])               # only the recent, unfinished one
        self.assertEqual((out['scanned'], out['skipped']), (1, 3))

    def test_quick_scan_still_finds_a_new_reply_on_a_recent_email(self):
        self.clock.advance(3600)
        gmail = CountingGmail(threads={'thr-new': [msg('m1', self.clock.t)]})
        out = ingest_all(self.store, gmail, apply=True, quick=True)
        self.assertEqual(out['new'].get('reply'), 1)
        self.assertEqual(self.store.blocked_reason('new@x.com'), 'REPLIED')

    def test_unknown_send_time_is_never_skipped(self):
        legacy = send(self.store, key='T|leg@x.com', tab='T', row=6, to='leg@x.com', gid='g5', tid='thr-leg')
        import sqlite3
        c = sqlite3.connect(self.store.db_path)
        c.execute('UPDATE messages SET sent_at=NULL WHERE id=?', (legacy['id'],))
        c.commit()
        c.close()
        gmail = CountingGmail()
        ingest_all(self.store, gmail, apply=True, quick=True)
        self.assertIn('thr-leg', gmail.fetched)

    def test_quick_scan_does_not_mark_a_full_scan(self):
        ingest_all(self.store, CountingGmail(), apply=True, quick=True)
        self.assertTrue(full_scan_due(self.store))
        ingest_all(self.store, CountingGmail(), apply=True)
        self.assertFalse(full_scan_due(self.store))
        self.clock.advance(25 * 3600)
        self.assertTrue(full_scan_due(self.store))               # due again after 24 hours

    def test_notices_are_still_scanned_in_quick_mode(self):
        calls = []
        gmail = CountingGmail()
        orig = gmail.find_bounces
        gmail.find_bounces = lambda *a, **k: calls.append(1) or orig(*a, **k)
        ingest_all(self.store, gmail, apply=True, quick=True)
        self.assertEqual(calls, [1])


class InboundGmail(CountingGmail):
    def __init__(self, inbound, **kw):
        super().__init__(**kw)
        self._inbound = inbound

    def inbound_thread_ids(self, days):
        return set(self._inbound)


class InboundFilterTests(QuickScanTests):
    def test_only_threads_with_new_incoming_mail_are_fetched(self):
        self.store.add_event(self.fresh['id'], 'open', self.clock.t, None, {}, 'o1')   # irrelevant to the filter
        send(self.store, key='T|p@x.com', tab='T', row=7, to='p@x.com', gid='g9', tid='thr-p')
        gmail = InboundGmail({'thr-p'}, threads={'thr-p': [msg('m9', self.clock.t + timedelta(hours=1))]})
        out = ingest_all(self.store, gmail, apply=True, quick=True)
        self.assertEqual(gmail.fetched, ['thr-p'])                    # thr-new had nothing incoming: not fetched
        self.assertEqual(out['new'].get('reply'), 1)
        self.assertEqual(self.store.blocked_reason('p@x.com'), 'REPLIED')

    def test_no_incoming_mail_means_no_thread_fetches_at_all(self):
        gmail = InboundGmail(set())
        ingest_all(self.store, gmail, apply=True, quick=True)
        self.assertEqual(gmail.fetched, [])

    def test_if_the_listing_is_too_big_everything_recent_is_checked(self):
        class Big(CountingGmail):
            def inbound_thread_ids(self, days):
                raise RuntimeError('too many')
        gmail = Big()
        ingest_all(self.store, gmail, apply=True, quick=True)
        self.assertEqual(gmail.fetched, ['thr-new'])

    def test_full_scan_ignores_the_filter(self):
        gmail = InboundGmail(set())
        ingest_all(self.store, gmail, apply=True)
        self.assertEqual(len(gmail.fetched), 4)


class RefreshModeTests(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.store = make_store(self.clock)
        send(self.store, key='T|a@x.com', tab='T', row=2, to='a@x.com', gid='g1', tid='thr-a')
        self.sheets = FakeSheetsRW(tab_data(['a@x.com', 'A', 'EMAIL_SENT', 'keep', '', '']))
        self.writer = writer_for(self.sheets)
        self.settings = TrackingSettings()

    def test_default_refresh_is_quick(self):
        info = refresh(self.store, CountingGmail(), self.writer, self.settings)
        self.assertEqual(info['mode'], 'quick')

    def test_background_job_runs_a_full_scan_when_due_then_quick(self):
        first = refresh(self.store, CountingGmail(), self.writer, self.settings, allow_full=True)
        second = refresh(self.store, CountingGmail(), self.writer, self.settings, allow_full=True)
        self.assertEqual((first['mode'], second['mode']), ('full', 'quick'))
        self.clock.advance(25 * 3600)
        third = refresh(self.store, CountingGmail(), self.writer, self.settings, allow_full=True)
        self.assertEqual(third['mode'], 'full')


if __name__ == '__main__':
    unittest.main()
