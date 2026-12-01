"""Templates: your own live in a git-ignored folder; the shipped samples can never be sent by accident."""
import os
import shutil
import subprocess
import tempfile
import unittest

import pytest

import main
from services.email_template_service import EmailTemplateService

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLES = os.path.join(ROOT, 'templates', 'examples')

# The placeholders each sample uses: this is the contract between a template and the spreadsheet columns.
EXPECTED = {
    'founder': ['Founders_Name', 'Company_Name', 'One_Specific_Thing_About_Their_Product_Or_Mission', 'Job_Role',
                'Location', 'One_Concrete_Achievement_With_A_Number'],
    'cold': ['Name', 'Job_Role', 'Something_Specific_A_Recent_Launch_Funding_News_Or_A_Gap_You_Could_Fill',
             'Previous_Company', 'One_Concrete_Achievement_With_A_Number', 'Location'],
    'recruiter': ['Recruiters_Name', 'Company_Name', 'Job_Role', 'Key_Skill_1', 'Key_Skill_2', 'Previous_Company',
                  'One_Concrete_Achievement_With_A_Number'],
    'followup': ['Name', 'One_New_Thing_A_Project_You_Shipped_A_Certification_Or_A_Relevant_Idea_For_Their_Company',
                 'Job_Role', 'Company_Name'],
}
SUBJECT_PLACEHOLDERS = {
    'founder': ['Company_Name', 'Job_Role'],
    'cold': ['Job_Role', 'Company_Name'],
    'recruiter': ['Job_Role'],
    'followup': ['Your_Original_Subject_Line'],
}


class ExampleTemplateTests(unittest.TestCase):
    def setUp(self):
        self.svc = EmailTemplateService(EXAMPLES)

    def test_each_sample_uses_exactly_the_documented_placeholders(self):
        for name, expected in EXPECTED.items():
            body = self.svc.placeholders(self.svc.load_template(name, 'txt'))
            self.assertEqual(sorted(body), sorted(expected), name)
            subject = self.svc.placeholders(self.svc.load_template(f'{name}_subject', 'txt'))
            self.assertEqual(sorted(subject), sorted(SUBJECT_PLACEHOLDERS[name]), name)

    def test_samples_are_marked_as_unedited(self):
        self.assertEqual(self.svc.find_unedited(),
                         ['cold.txt', 'followup.txt', 'founder.txt', 'recruiter.txt', 'recruiter_subject.txt'])

    def test_samples_contain_no_phone_number_or_real_email_address(self):
        import re
        for name in os.listdir(EXAMPLES):
            text = open(os.path.join(EXAMPLES, name), encoding='utf-8').read()
            self.assertIsNone(re.search(r'\d{8,}', text), name)                 # no phone-like digit runs
            self.assertIsNone(re.search(r'[\w.+-]+@[\w-]+\.[\w.]+', text), name)  # no email addresses


class GuardTests(unittest.TestCase):
    def test_a_folder_of_edited_templates_is_accepted(self):
        folder = tempfile.mkdtemp()
        for name in ('founder.txt', 'founder_subject.txt'):
            with open(os.path.join(folder, name), 'w', encoding='utf-8') as f:
                f.write('Hi {{Name}}, this is my own wording.')
        svc = EmailTemplateService(folder)
        self.assertEqual(svc.find_unedited(), [])
        main.guard_templates(svc, send=True)                                      # no exception

    def test_a_real_send_refuses_to_start_with_sample_text(self):
        folder = tempfile.mkdtemp()
        shutil.copy(os.path.join(EXAMPLES, 'founder.txt'), folder)
        with pytest.raises(SystemExit) as stop:
            main.guard_templates(EmailTemplateService(folder), send=True)
        self.assertIn('NOT SENDING', str(stop.value))
        self.assertIn('founder.txt', str(stop.value))

    def test_a_preview_does_not_need_the_guard(self):
        folder = tempfile.mkdtemp()
        shutil.copy(os.path.join(EXAMPLES, 'founder.txt'), folder)
        main.guard_templates(EmailTemplateService(folder), send=False)           # previews may use samples

    def test_a_missing_template_says_where_to_copy_the_sample_from(self):
        with pytest.raises(FileNotFoundError) as err:
            EmailTemplateService(tempfile.mkdtemp()).load_template('founder', 'txt')
        self.assertIn('templates/examples', str(err.value))

    def test_a_missing_folder_is_not_an_error_for_the_guard(self):
        self.assertEqual(EmailTemplateService(os.path.join(tempfile.gettempdir(), 'no-such-folder-xyz')).find_unedited(), [])


class PrivacyOfYourTemplatesTests(unittest.TestCase):
    def test_top_level_template_files_are_git_ignored(self):
        if not os.path.isdir(os.path.join(ROOT, '.git')):
            self.skipTest('not a git checkout')
        for name in ('founder.txt', 'cold_subject.txt'):
            ignored = subprocess.run(['git', 'check-ignore', '-q', os.path.join('templates', name)], cwd=ROOT)
            self.assertEqual(ignored.returncode, 0, name)
        shown = subprocess.run(['git', 'check-ignore', '-q', 'templates/examples/founder.txt'], cwd=ROOT)
        self.assertEqual(shown.returncode, 1)                                      # the samples ARE tracked


if __name__ == '__main__':
    unittest.main()
