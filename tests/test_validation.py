import unittest
from datetime import date, time

from riverside.business import validation
from riverside.errors import ValidationError
from riverside.nhs_numbers import is_valid_nhs_number


class NhsNumberTests(unittest.TestCase):
    def test_check_digit(self):
        cases = [
            ("9990000018", True),
            ("9990000019", False),
            ("999000001", False),
            ("99900000AB", False),
            ("", False),
        ]
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertIs(is_valid_nhs_number(value), expected)

    def test_spaces_are_removed(self):
        self.assertEqual(validation.clean_nhs_number("999 000 0018"), "9990000018")


class NameTests(unittest.TestCase):
    def test_valid_names(self):
        for value in ["Alice", "Mary-Jane", "O'Neil", "Van Der Berg"]:
            with self.subTest(value=value):
                self.assertEqual(validation.clean_name(value), value)

    def test_invalid_names(self):
        for value in ["", "   ", "R2D2", "Robert'); DROP TABLE patients;--", "A" * 101]:
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    validation.clean_name(value)


class ContactDetailTests(unittest.TestCase):
    def test_postcodes(self):
        cases = [("tw1 4sx", "TW1 4SX"), ("TW14SX", "TW1 4SX"), ("SW1A 1AA", "SW1A 1AA"), ("", None)]
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(validation.clean_postcode(value), expected)

    def test_invalid_postcodes(self):
        for value in ["12345", "TW1", "not a postcode"]:
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    validation.clean_postcode(value)

    def test_email_is_lowercased(self):
        self.assertEqual(validation.clean_email("Alice.Brown@Example.com"), "alice.brown@example.com")

    def test_invalid_emails(self):
        for value in ["alice", "alice@", "alice@example", "a b@example.com"]:
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    validation.clean_email(value)

    def test_phone_is_stored_as_digits_only(self):
        self.assertEqual(validation.clean_phone("07700 900123"), "07700900123")

    def test_invalid_phone_numbers(self):
        for value in ["123", "phone number", "0770090012345678", "+447700900123", "07700-900123", "77009001234"]:
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    validation.clean_phone(value)


class DateAndTimeTests(unittest.TestCase):
    def test_dates_and_times_are_parsed(self):
        self.assertEqual(validation.parse_date("2030-01-14"), date(2030, 1, 14))
        self.assertEqual(validation.parse_time("09:30"), time(9, 30))

    def test_invalid_dates(self):
        for value in ["14/01/2030", "2030-02-30", "tomorrow"]:
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    validation.parse_date(value)

    def test_invalid_times(self):
        for value in ["9.30", "25:00", "noon"]:
            with self.subTest(value=value):
                with self.assertRaises(ValidationError):
                    validation.parse_time(value)

    def test_date_of_birth_rules(self):
        today = date(2030, 1, 7)
        validation.check_date_of_birth(date(1990, 1, 1), today)
        with self.assertRaises(ValidationError):
            validation.check_date_of_birth(date(2031, 1, 1), today)
        with self.assertRaises(ValidationError):
            validation.check_date_of_birth(date(1900, 1, 1), today)


if __name__ == "__main__":
    unittest.main()
