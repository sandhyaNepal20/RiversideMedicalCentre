import re
from datetime import date, datetime, time

from riverside.errors import ValidationError
from riverside.nhs_numbers import is_valid_nhs_number

NAME_PATTERN = re.compile(r"^[A-Za-z][A-Za-z' -]*$")
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
POSTCODE_PATTERN = re.compile(r"^[A-Z]{1,2}[0-9][A-Z0-9]? ?[0-9][A-Z]{2}$")


def clean_name(value, field="Name"):
    value = (value or "").strip()
    if not value:
        raise ValidationError(f"{field} is required.")
    if len(value) > 100:
        raise ValidationError(f"{field} must be 100 characters or fewer.")
    if not NAME_PATTERN.match(value):
        raise ValidationError(f"{field} can only contain letters, spaces, hyphens and apostrophes.")
    return value


def clean_text(value, field, max_length=255, required=False):
    value = (value or "").strip()
    if not value:
        if required:
            raise ValidationError(f"{field} is required.")
        return None
    if len(value) > max_length:
        raise ValidationError(f"{field} must be {max_length} characters or fewer.")
    return value


def clean_nhs_number(value):
    digits = (value or "").replace(" ", "")
    if not is_valid_nhs_number(digits):
        raise ValidationError("NHS number must be 10 digits with a valid check digit.")
    return digits


def clean_email(value):
    value = (value or "").strip().lower()
    if not value:
        return None
    if not EMAIL_PATTERN.match(value):
        raise ValidationError("Email address is not valid.")
    return value


def clean_phone(value):
    """UK phone number: 11 digits starting with 0. Spaces are allowed when typing but not stored."""
    digits = (value or "").replace(" ", "")
    if not digits:
        return None
    if not digits.isdigit():
        raise ValidationError("Phone number can only contain digits.")
    if len(digits) != 11 or not digits.startswith("0"):
        raise ValidationError("Phone number must be 11 digits and start with 0, for example 07700900123.")
    return digits


def clean_postcode(value):
    value = (value or "").strip().upper()
    if not value:
        return None
    if not POSTCODE_PATTERN.match(value):
        raise ValidationError("Postcode is not a valid UK postcode.")
    if " " not in value:
        value = f"{value[:-3]} {value[-3:]}"
    return value


def parse_date(value, field="Date"):
    if isinstance(value, date):
        return value
    try:
        return datetime.strptime((value or "").strip(), "%Y-%m-%d").date()
    except ValueError:
        raise ValidationError(f"{field} must be in the format YYYY-MM-DD.") from None


def parse_time(value, field="Time"):
    if isinstance(value, time):
        return value
    try:
        return datetime.strptime((value or "").strip(), "%H:%M").time()
    except ValueError:
        raise ValidationError(f"{field} must be in the format HH:MM.") from None


def check_date_of_birth(date_of_birth, today):
    if date_of_birth > today:
        raise ValidationError("Date of birth cannot be in the future.")
    if today.year - date_of_birth.year > 120:
        raise ValidationError("Date of birth is more than 120 years ago.")
