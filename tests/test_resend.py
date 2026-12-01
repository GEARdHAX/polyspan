"""`resend`: email EARLIER recipients again (same template, current cell values). Mocks only; nothing real is sent."""
import unittest

from main import parse_rows, resolve_tab
from tests.test_outreach import ACH, K_FOUNDER, sheet_data
from tests.test_refresh_and_send import CampaignGmail, Env
from tests.test_tracking_core import send
from tests.test_tracking_integration import FakeSheetsRW

TAB = 'T-Founders'
HEAD = ['Merge status', 'Founders Name', 'Email', 'Company_Name', 'Job Role', 'Location', ACH, K_FOUNDER]


def founder_rows():
    def row(status, name, email, thing):
        return [status, name, email, name + 'Co', 'Engineer', 'Delhi', 'cut costs 30%', thing]
    return [HEAD,
            row('EMAIL_SENT', 'A', 'a@f.com', 'NEW thing about A'),        # row 2  -> resent
            row('EMAIL_OPENED', 'B', 'b@f.com', 'NEW thing about B'),      # row 3  -> resent
            row('BOUNCED', 'C', 'c@f.com', 'x'),                           # row 4  -> skipped
            row('', 'D', 'd@f.com', 'x'),                                  # row 5  -> never emailed: skipped
            row('RESPONDED', 'E', 'e@f.com', 'x'),                         # row 6  -> skipped
            row('EMAIL_SENT', 'F', 'f@f.com', 'NEW thing about F'),        # row 7  -> resent
            row('BOUNCE_TEMPORARY', 'G', 'g@f.com', 'x'),                  # row 8  -> skipped
            row('EMAIL_SENT', 'H', 'h@f.com', 'x'),                        # row 9  -> replied in another tab: skipped
            row('EMAIL_SENT', 'J', 'j@f.com', 'x')]                        # row 10 -> outside the chosen rows


def data():
    d = sheet_data()
    d[TAB] = founder_rows()
    d['T-Cold'].append(['Hal', 'h@f.com', 'Analyst', 'HCo', 'PrevC', 'Pune', 'a', 'b', 'RESPONDED'])
    return d


class ResendTests(Env):
    def go(self, rows=range(2, 10), round_=2, sheets=None, gmail=None, apply=True):
        sheets = sheets or FakeSheetsRW(data())
        gmail = gmail or CampaignGmail()
        o = self.outreach(sheets, gmail)
        o.send_enabled = apply
        o.resend = (TAB, round_, set(rows))
        results = self.run_send(o) if apply else o.process_all()
        return results, sheets, gmail

    def test_only_earlier_recipients_with_a_good_status_are_emailed_again(self):
        results, _, gmail = self.go()
        self.assertEqual(self.sent_to(gmail), ['a@f.com', 'b@f.com', 'f@f.com'])
        why = {r['to']: r['status'] for r in results if r.get('to')}
        self.assertEqual(why['c@f.com'], 'FLAG_BOUNCED')
        self.assertEqual(why['d@f.com'], 'SKIP_NEVER_SENT')
        self.assertEqual(why['e@f.com'], 'SKIP_RESPONDED')
        self.assertEqual(why['g@f.com'], 'FLAG_BOUNCE_TEMPORARY')
        self.assertEqual(why['h@f.com'], 'SKIP_REPLIED_ELSEWHERE')

    def test_rows_outside_the_chosen_range_and_other_tabs_are_untouched(self):
        results, _, gmail = self.go(rows=range(2, 4))
        self.assertEqual(self.sent_to(gmail), ['a@f.com', 'b@f.com'])
        self.assertTrue(all(r['tab'] == TAB and r['row'] in (2, 3) for r in results))

    def test_the_current_cell_values_are_in_the_email_and_the_template_is_the_founder_one(self):
        _, _, gmail = self.go(rows=[2])
        sent = gmail.sent[0]
        self.assertIn('NEW thing about A', sent['body'])
        self.assertIn("I'll keep this short, because I know founders read their own email.", sent['body'])   # founder template
        self.assertEqual(sent['subject'], "Helping ACo as your next Engineer")
        self.assertTrue(sent['attach'])                                                  # resume still attached

    def test_the_merge_status_cells_are_never_written(self):
        _, sheets, _ = self.go()
        self.assertEqual([c for c in sheets.updates if c[0].startswith("'T-Founders'")], [])
        self.assertEqual([r[0] for r in sheets.data[TAB][1:4]], ['EMAIL_SENT', 'EMAIL_OPENED', 'BOUNCED'])

    def test_running_the_same_round_again_sends_nothing(self):
        sheets = FakeSheetsRW(data())
        self.go(sheets=sheets)
        again = CampaignGmail()
        results, _, gmail = self.go(sheets=sheets, gmail=again)
        self.assertEqual(again.attempts, [])
        self.assertEqual({r['status'] for r in results if r['to'] in ('a@f.com', 'b@f.com', 'f@f.com')},
                         {'SKIP_ALREADY_RESENT'})

    def test_a_new_round_may_reach_them_again(self):
        sheets = FakeSheetsRW(data())
        self.go(sheets=sheets, round_=2)
        third = CampaignGmail()
        self.go(sheets=sheets, gmail=third, round_=3)
        self.assertEqual(sorted(third.attempts), ['a@f.com', 'b@f.com', 'f@f.com'])

    def test_preview_sends_nothing(self):
        results, _, gmail = self.go(apply=False)
        self.assertEqual(gmail.attempts, [])
        previews = sorted(r['to'] for r in results if r['status'] == 'PREVIEW')
        self.assertEqual(previews, ['a@f.com', 'b@f.com', 'f@f.com'])

    def test_a_bounce_recorded_in_the_tracking_db_blocks_the_resend(self):
        m = send(self.store, key=f'{TAB}|a@f.com', tab=TAB, row=2, to='a@f.com', gid='gA', tid='tA')
        self.store.add_event(m['id'], 'bounce', self.store.clock(), 'n1', {}, 'bounce:n1:a@f.com')
        _, _, gmail = self.go()
        self.assertNotIn('a@f.com', gmail.attempts)

    def test_the_last_moment_check_still_stops_a_row_that_changed(self):
        sheets = FakeSheetsRW(data())
        sheets.fresh_override[(TAB, 2)] = ['RESPONDED', 'A', 'a@f.com', 'ACo', 'Engineer', 'Delhi', 'a', 'b']
        _, _, gmail = self.go(sheets=sheets)
        self.assertNotIn('a@f.com', gmail.attempts)
        self.assertIn('b@f.com', gmail.attempts)

    def test_a_normal_send_never_emails_these_rows_again(self):
        # resend mode is opt-in: without it, EMAIL_SENT / EMAIL_OPENED rows stay skipped
        sheets, gmail = FakeSheetsRW(data()), CampaignGmail()
        o = self.outreach(sheets, gmail)
        self.run_send(o)
        self.assertNotIn('a@f.com', gmail.attempts)
        self.assertNotIn('b@f.com', gmail.attempts)


class HelperTests(unittest.TestCase):
    def test_parse_rows(self):
        self.assertEqual(parse_rows('46-48'), {46, 47, 48})
        self.assertEqual(parse_rows('3, 5,7-8'), {3, 5, 7, 8})
        for bad in ('', 'x', '9-3', '1', '0-5', '2-99999'):
            with self.assertRaises(ValueError):
                parse_rows(bad)

    def test_resolve_tab(self):
        tabs = ['01 - HR and Recruiter', '02 - CEO and Founder', '03 - Speculative']
        self.assertEqual(resolve_tab('02', tabs), '02 - CEO and Founder')
        self.assertEqual(resolve_tab('founder', tabs), '02 - CEO and Founder')
        self.assertEqual(resolve_tab('02 - CEO and Founder', tabs), '02 - CEO and Founder')
        self.assertIsNone(resolve_tab('', tabs))
        self.assertIsNone(resolve_tab('zzz', tabs))
        self.assertIsNone(resolve_tab('0', tabs))     # ambiguous: refuse rather than guess


if __name__ == '__main__':
    unittest.main()
