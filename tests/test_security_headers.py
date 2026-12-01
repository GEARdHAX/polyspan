"""Email header injection and address validation regression tests.

The REAL `GmailService.send_email` (the code that builds the MIME message) runs against a FAKE Gmail API object, so
nothing is ever sent and no credentials are used. These tests exist because a sheet cell flows into the subject and
the recipient, and a line break there must never be able to add headers such as Bcc.
"""
import base64
import email
from email.errors import HeaderParseError, MessageError

import pytest

from services.gmail_service import GmailService
from services.outreach_service import EMAIL_RE, definitely_not_sent
from tests.test_outreach import sheet_data
from tests.test_refresh_and_send import Env
from tests.test_tracking_integration import FakeSheetsRW

pytestmark = pytest.mark.allow_send_email_method    # lets send_email run, but only against the fake API below


class FakeGmailApi:
    """Stands in for googleapiclient's service object: records the raw message instead of sending it."""

    def __init__(self):
        self.bodies = []

    def users(self):
        return self

    def messages(self):
        return self

    def send(self, userId, body):
        self.bodies.append(body)
        return self

    def execute(self):
        return {'id': 'm1', 'threadId': 't1'}


class RealMimeGmail(GmailService):
    """The real send_email/MIME code with the OAuth constructor skipped (no credentials are ever read)."""

    def __init__(self):
        self.service = FakeGmailApi()

    def parsed(self, index=0):
        return email.message_from_bytes(base64.urlsafe_b64decode(self.service.bodies[index]['raw']))


def test_a_normal_message_is_built_correctly():
    g = RealMimeGmail()
    g.send_email('a@b.com', 'Hello there', 'Body text', subtype='plain')
    msg = g.parsed()
    assert msg['To'] == 'a@b.com' and msg['Subject'] == 'Hello there'
    assert msg['Bcc'] is None and msg['Cc'] is None


@pytest.mark.parametrize('subject', [
    'Hi\nBcc: evil@example.com',
    'Hi\r\nBcc: evil@example.com',
    'Hi\rBcc: evil@example.com',
    'Hi\nCc: evil@example.com\nX-Evil: 1',
])
def test_a_line_break_in_the_subject_cannot_add_a_header(subject):
    g = RealMimeGmail()
    try:
        g.send_email('a@b.com', subject, 'Body', subtype='plain')
    except Exception as exc:                       # rejected before anything reaches Gmail: the safe outcome
        assert isinstance(exc, MessageError), type(exc)
        assert g.service.bodies == []
        return
    msg = g.parsed()                               # or accepted, but then it must be harmless
    assert msg['Bcc'] is None and msg['Cc'] is None and msg['X-Evil'] is None


@pytest.mark.parametrize('to', [
    'a@b.com\nBcc: evil@example.com',
    'a@b.com\r\nCc: evil@example.com',
    'a@b.com\nSubject: hijacked',
])
def test_a_line_break_in_the_recipient_cannot_add_a_header(to):
    g = RealMimeGmail()
    try:
        g.send_email(to, 'Hello', 'Body', subtype='plain')
    except Exception:
        assert g.service.bodies == []
        return
    msg = g.parsed()
    assert msg['Bcc'] is None and msg['Cc'] is None
    assert msg.get_all('Subject') == ['Hello']


@pytest.mark.parametrize('bad', [
    'a@b.com\n', 'a@b.com\r\n', 'a@b.com\nBcc: x@y.com', 'a@b.com, c@d.com', 'a@b.com;c@d.com', '<a@b.com>',
    'a@b.com>', 'a b@c.com', 'a@b', '', ' a@b.com', 'a@b.com ', 'a@b.com\x00', '@b.com', 'a@.com',
])
def test_the_address_check_rejects_injection_and_junk(bad):
    assert EMAIL_RE.match(bad) is None, repr(bad)


@pytest.mark.parametrize('good', ['a@b.com', 'first.last+tag@sub.example.co.in', 'A_B-c%d@x-y.org'])
def test_the_address_check_accepts_normal_addresses(good):
    assert EMAIL_RE.match(good)


def test_a_header_build_failure_counts_as_definitely_not_sent():
    assert definitely_not_sent(HeaderParseError('x')) is True
    assert definitely_not_sent(RuntimeError('network?')) is False      # unknown failures stay "uncertain"


class SubjectWithLineBreakEndToEnd(Env):
    """A sheet cell containing a line break ends up in the subject: the row fails safely and is NOT parked."""

    def test_the_row_fails_without_a_send_and_is_not_marked_uncertain(self):
        data = sheet_data()
        data['T-Founders'][1][3] = 'FCo\nBcc: evil@example.com'        # Company_Name of fay@f.com
        gmail = RealMimeGmail()
        outreach = self.outreach(FakeSheetsRW(data), gmail)
        results = outreach.process_all()
        fay = next(r for r in results if r.get('to') == 'fay@f.com')
        self.assertEqual(fay['status'], 'SEND_FAILED')
        self.assertFalse(fay['uncertain'])
        self.assertEqual(self.store.uncertain_messages(), [])
        raw = [base64.urlsafe_b64decode(b['raw']).decode('utf-8', 'replace') for b in gmail.service.bodies]
        self.assertFalse(any('evil@example.com' in r for r in raw))      # nothing with the injected text left


if __name__ == '__main__':
    pytest.main([__file__])
