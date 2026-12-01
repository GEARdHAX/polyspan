"""`clear-bounced`: clears a BOUNCED status cell (value + format) only if the tracking DB has a bounce. Mocks only."""
import unittest

from services.clear_bounced import TARGET, clear_requests, find_bounced, plan
from services.outreach_service import load_mapping
from tests.test_tracking_core import make_store, send

CFG = {
    'header_row': 1, 'merge_status_header': 'Merge status', 'sent_value': 'EMAIL_SENT',
    'tabs': {'T': {'template': 'founder', 'email_header': 'Email', 'attach_resume': False, 'field_map': {}}},
}
HEAD = ['Merge status', 'Name', 'Email']


class FakeSheets:
    def __init__(self, values):
        self.values = {'T': values}

    def list_tabs(self, sheet_id):
        return list(self.values)

    def get_tab_values(self, sheet_id, tab):
        return [list(r) for r in self.values[tab]]


class SplitTests(unittest.TestCase):
    def setUp(self):
        self.store = make_store()
        self.rows = [HEAD,
                     ['BOUNCED', 'A', 'a@x.com'],        # row 2: bounced + bounce on record -> clear
                     ['BOUNCED', 'B', 'b@x.com'],        # row 3: bounced, NO record -> keep
                     ['bounced ', 'C', 'c@x.com'],       # row 4: case/space-insensitive -> clear if recorded
                     ['EMAIL_SENT', 'D', 'd@x.com'],     # row 5: not bounced -> ignored
                     ['BOUNCED', 'E', ''],               # row 6: no address -> keep
                     ['BOUNCE_TEMPORARY', 'F', 'f@x.com']]
        for row, to in ((2, 'a@x.com'), (4, 'c@x.com')):
            m = send(self.store, key=f'T|{to}', tab='T', row=row, to=to, gid=f'g{row}', tid=f't{row}')
            self.store.add_event(m['id'], 'bounce', self.store.clock(), f'n{row}', {}, f'bounce:n{row}:{to}')

    def test_only_bounced_rows_with_a_record_are_cleared(self):
        col, clear, keep = find_bounced(self.rows, CFG, 'T', self.store)
        self.assertEqual(col, 0)
        self.assertEqual([i['row'] for i in clear], [2, 4])
        self.assertEqual([(i['row'], i['reason']) for i in keep],
                         [(3, 'no bounce on record in the tracking database'), (6, 'no email address in the row')])

    def test_no_store_means_nothing_is_cleared(self):
        _, clear, keep = find_bounced(self.rows, CFG, 'T', None)
        self.assertEqual(clear, [])
        self.assertEqual(len(keep), 4)   # all four BOUNCED rows are kept when there is no tracking DB

    def test_plan_reads_each_mapped_tab(self):
        p = plan(FakeSheets(self.rows), 'SID', CFG, self.store)
        self.assertEqual(sorted(p), ['T'])
        self.assertEqual(len(p['T']['clear']), 2)


class RequestTests(unittest.TestCase):
    def test_each_cell_is_cleared_completely(self):
        reqs = clear_requests(42, 3, [5, 9])
        self.assertEqual(len(reqs), 2)
        r = reqs[0]['repeatCell']
        self.assertEqual(r['range'], {'sheetId': 42, 'startRowIndex': 4, 'endRowIndex': 5,
                                      'startColumnIndex': 3, 'endColumnIndex': 4})
        self.assertEqual(r['cell'], {})                       # empty cell = no value, no format
        self.assertIn('userEnteredValue', r['fields'])
        self.assertIn('userEnteredFormat', r['fields'])      # colour, font, borders, number format

    def test_only_the_status_column_is_targeted(self):
        for req in clear_requests(1, 0, range(2, 50)):
            self.assertEqual((req['repeatCell']['range']['startColumnIndex'],
                              req['repeatCell']['range']['endColumnIndex']), (0, 1))


class ApplySafetyTests(unittest.TestCase):
    def test_a_sheet_changed_after_planning_is_not_written(self):
        from services.clear_bounced import apply_plan

        class Changing(FakeSheets):
            def get_tab_values(self, sheet_id, tab):
                rows = super().get_tab_values(sheet_id, tab)
                rows[1][1] = 'someone else'           # changed between planning and writing
                return rows

        store = make_store()
        m = send(store, key='T|a@x.com', tab='T', row=2, to='a@x.com', gid='g2', tid='t2')
        store.add_event(m['id'], 'bounce', store.clock(), 'n2', {}, 'bounce:n2:a@x.com')
        rows = [HEAD, ['BOUNCED', 'A', 'a@x.com']]
        planned = plan(FakeSheets(rows), 'SID', CFG, store)

        class NoWrite:
            def spreadsheets(self):
                raise AssertionError('must not touch the sheet when the plan is stale')

        with self.assertRaises(RuntimeError):
            apply_plan(NoWrite(), Changing(rows), 'SID', CFG, store, planned, backup_dir='/nonexistent-ok')


class MappingTests(unittest.TestCase):
    def test_every_mapped_tab_is_covered(self):
        cfg = load_mapping('tab_mapping.example.json')
        self.assertEqual(len(cfg['tabs']), 4)
        self.assertEqual(TARGET, 'bounced')


if __name__ == '__main__':
    unittest.main()
