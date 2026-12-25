"""Unit tests for GoogleSheetsService helper methods (task 02)."""
import unittest

from services.google_sheets_service import GoogleSheetsService


class TestIsValidEmail(unittest.TestCase):
    def test_valid_email(self):
        self.assertTrue(GoogleSheetsService.is_valid_email("name@example.com"))

    def test_valid_email_with_dots_and_plus(self):
        self.assertTrue(
            GoogleSheetsService.is_valid_email("first.last+tag@sub.example.co")
        )

    def test_surrounding_whitespace_is_ignored(self):
        self.assertTrue(GoogleSheetsService.is_valid_email("  name@example.com  "))

    def test_missing_at_sign(self):
        self.assertFalse(GoogleSheetsService.is_valid_email("name.example.com"))

    def test_missing_domain_dot(self):
        self.assertFalse(GoogleSheetsService.is_valid_email("name@example"))

    def test_empty_and_none(self):
        self.assertFalse(GoogleSheetsService.is_valid_email(""))
        self.assertFalse(GoogleSheetsService.is_valid_email(None))


class TestNormalizeEmail(unittest.TestCase):
    def test_strips_and_lowercases(self):
        self.assertEqual(
            GoogleSheetsService.normalize_email("  Name@Example.COM  "),
            "name@example.com",
        )

    def test_empty_and_none(self):
        self.assertEqual(GoogleSheetsService.normalize_email(""), "")
        self.assertEqual(GoogleSheetsService.normalize_email(None), "")


class TestCleanCellValue(unittest.TestCase):
    def test_strips_whitespace(self):
        self.assertEqual(GoogleSheetsService.clean_cell_value("  hello  "), "hello")

    def test_none_becomes_empty_string(self):
        self.assertEqual(GoogleSheetsService.clean_cell_value(None), "")

    def test_non_string_becomes_string(self):
        self.assertEqual(GoogleSheetsService.clean_cell_value(42), "42")


class TestExtractSpreadsheetId(unittest.TestCase):
    def test_full_url(self):
        url = "https://docs.google.com/spreadsheets/d/ABC123_-xyz/edit#gid=0"
        self.assertEqual(GoogleSheetsService.extract_spreadsheet_id(url), "ABC123_-xyz")

    def test_raw_id_is_returned_as_is(self):
        self.assertEqual(
            GoogleSheetsService.extract_spreadsheet_id("ABC123_-xyz"), "ABC123_-xyz"
        )

    def test_empty_and_none(self):
        self.assertEqual(GoogleSheetsService.extract_spreadsheet_id(""), "")
        self.assertEqual(GoogleSheetsService.extract_spreadsheet_id(None), "")


class TestColumnLetterToIndex(unittest.TestCase):
    def test_single_letters(self):
        self.assertEqual(GoogleSheetsService.column_letter_to_index("A"), 0)
        self.assertEqual(GoogleSheetsService.column_letter_to_index("Z"), 25)

    def test_double_letters(self):
        self.assertEqual(GoogleSheetsService.column_letter_to_index("AA"), 26)
        self.assertEqual(GoogleSheetsService.column_letter_to_index("AB"), 27)

    def test_lowercase_is_accepted(self):
        self.assertEqual(GoogleSheetsService.column_letter_to_index("b"), 1)

    def test_invalid_input(self):
        self.assertEqual(GoogleSheetsService.column_letter_to_index(""), -1)
        self.assertEqual(GoogleSheetsService.column_letter_to_index("A1"), -1)
        self.assertEqual(GoogleSheetsService.column_letter_to_index(None), -1)


if __name__ == "__main__":
    unittest.main()
