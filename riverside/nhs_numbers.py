WEIGHTS = range(10, 1, -1)
TEST_PREFIX = "999"


def check_digit(first_nine):
    """Work out the modulus 11 check digit. Returns None if no valid digit exists."""
    total = sum(int(digit) * weight for digit, weight in zip(first_nine, WEIGHTS))
    result = 11 - total % 11
    if result == 11:
        return 0
    if result == 10:
        return None
    return result


def is_valid_nhs_number(value):
    if len(value) != 10 or not value.isdigit():
        return False
    return check_digit(value[:9]) == int(value[9])


def make_test_nhs_number(sequence):
    """Build a synthetic NHS number in the 999 range, which is never issued to real people."""
    first_nine = f"{TEST_PREFIX}{sequence:06d}"
    digit = check_digit(first_nine)
    if digit is None:
        return None
    return f"{first_nine}{digit}"
