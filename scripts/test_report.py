"""Runs the unittest suite and writes the results as evidence: a full log and a test report with the key test case table."""

import io
import platform
import sqlite3
import sys
import time
import unittest
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVIDENCE = ROOT / "evidence"

KEY_CASES = [
    ("T01", "test_database_constraints.DatabaseConstraintTests.test_foreign_keys_are_switched_on",
     "PRAGMA foreign_keys", "Returns 1 (on)"),
    ("T02", "test_database_constraints.DatabaseConstraintTests.test_appointment_for_missing_patient_is_rejected",
     "Appointment with patient_id 9999", "Foreign key error, nothing saved"),
    ("T03", "test_database_constraints.DatabaseConstraintTests.test_unknown_status_is_rejected",
     "status = 'Maybe'", "CHECK status_allowed fails"),
    ("T04", "test_database_constraints.DatabaseConstraintTests.test_professional_cannot_be_given_service_they_do_not_offer",
     "GP booked for Vaccination", "Composite foreign key fails"),
    ("T05", "test_database_constraints.DatabaseConstraintTests.test_same_slot_cannot_be_booked_twice",
     "Two bookings, same GP, date and 09:00", "Partial unique index fails with friendly message"),
    ("T06", "test_database_constraints.DatabaseConstraintTests.test_cancelled_slot_can_be_reused",
     "Cancelled booking then new booking in same slot", "Both rows saved"),
    ("T07", "test_database_constraints.DatabaseConstraintTests.test_duplicate_nhs_number_is_rejected",
     "Second patient with NHS number 9990000018", "UNIQUE fails"),
    ("T08", "test_database_constraints.DatabaseConstraintTests.test_invalid_date_text_is_rejected",
     "Raw SQL insert with date_of_birth '1990-13-45'", "CHECK fails"),
    ("T09", "test_database_constraints.DatabaseConstraintTests.test_availability_must_end_after_it_starts",
     "Availability 14:00 to 13:00", "CHECK fails"),
    ("T10", "test_database_constraints.DatabaseConstraintTests.test_patient_with_appointments_cannot_be_deleted",
     "Delete patient who has an appointment", "ON DELETE RESTRICT blocks it"),
    ("T11", "test_database_constraints.DatabaseConstraintTests.test_failed_transaction_leaves_nothing_behind",
     "Valid and invalid insert in one unit of work", "Whole transaction rolled back"),
    ("T12", "test_repositories.PatientCrudTests.test_patient_crud_through_repository",
     "Add, read, update phone, delete", "Each change visible in the next read"),
    ("T13", "test_repositories.RepositoryQueryTests.test_search_text_is_treated_as_data_not_sql",
     "Search for ' OR '1'='1", "No rows returned, table unchanged"),
    ("T14", "test_validation.NhsNumberTests.test_check_digit",
     "Valid and invalid NHS numbers", "Only correct check digits accepted"),
    ("T15", "test_validation.NameTests.test_invalid_names",
     "Blank, digits, SQL text, 101 characters", "ValidationError for each"),
    ("T16", "test_validation.DateAndTimeTests.test_invalid_dates",
     "14/01/2030, 2030-02-30, tomorrow", "ValidationError for each"),
    ("T17", "test_patients.PatientServiceTests.test_same_name_and_birthday_is_flagged_as_duplicate",
     "alice BROWN 1980-05-01 (Alice Brown exists)", "Possible duplicate error"),
    ("T18", "test_appointments.BookingTests.test_cannot_book_in_the_past",
     "Booking dated before today", "ValidationError"),
    ("T19", "test_appointments.BookingTests.test_must_fit_inside_working_hours",
     "08:45, 11:50, 13:00 (hours 09:00-12:00)", "BookingConflictError for each"),
    ("T20", "test_appointments.BookingTests.test_overlapping_booking_for_professional_is_rejected",
     "30 minute booking at 09:00, then 09:15", "BookingConflictError"),
    ("T21", "test_appointments.BookingTests.test_back_to_back_bookings_are_allowed",
     "30 minute booking at 09:00, then 09:30", "Both booked"),
    ("T22", "test_appointments.BookingTests.test_patient_cannot_be_in_two_places",
     "Same patient, two professionals, both 09:00", "BookingConflictError"),
    ("T23", "test_appointments.StatusChangeTests.test_status_cannot_go_back_to_scheduled",
     "Completed then Cancelled", "ValidationError"),
    ("T24", "test_appointments.StatusChangeTests.test_future_appointment_cannot_be_completed",
     "Next week's appointment marked Completed", "ValidationError"),
    ("T25", "test_patients.PatientServiceTests.test_deactivating_patient_cancels_future_appointments",
     "Deactivate patient with one future booking", "1 appointment cancelled"),
    ("T26", "test_records.RecordServiceTests.test_record_only_for_completed_appointment",
     "Record on a Scheduled appointment", "ValidationError"),
    ("T27", "test_auth.LoginTests.test_login_fails_with_same_message",
     "Wrong password, unknown user, SQL injection text", "Same message: Invalid username or password."),
    ("T28", "test_auth.LoginTests.test_account_locks_after_five_failures",
     "5 wrong passwords, then the right one", "Account locked, right password refused"),
    ("T29", "test_auth.LoginTests.test_lock_expires",
     "Clock moved on 16 minutes", "Login works again"),
    ("T30", "test_auth.PasswordTests.test_password_is_hashed_with_salt",
     "Same password hashed twice", "Different hashes, no plain text"),
    ("T31", "test_auth.PermissionTests.test_role_permissions",
     "8 role and permission pairs", "Only allowed pairs return True"),
    ("T32", "test_records.RecordServiceTests.test_notes_hidden_from_receptionist_in_history",
     "History viewed by receptionist and by GP", "Notes blank for receptionist only"),
    ("T33", "test_records.RecordServiceTests.test_viewing_record_is_audited",
     "GP opens a record", "Audit row: view appointment_records"),
    ("T34", "test_records.RecordServiceTests.test_other_clinician_cannot_write_record",
     "Nurse writes outcome for GP's appointment", "PermissionDeniedError"),
    ("T35", "test_reports.ReportTests.test_daily_schedule_joins_tables_and_sorts_by_time",
     "3 appointments today", "Rows sorted 09:00, 09:30, 10:00 with names joined"),
    ("T36", "test_reports.ReportTests.test_workload_counts_and_sums",
     "GP has 15 and 30 minute appointments", "2 appointments, 45 minutes"),
    ("T37", "test_reports.ReportTests.test_busy_days_uses_having",
     "HAVING COUNT(*) >= 2", "Only today returned"),
    ("T38", "test_reports.ReportTests.test_top_professionals_ranking",
     "RANK() per month, top 1", "Sarah Okafor ranked 1"),
    ("T39", "test_reports.ReportTests.test_utilization",
     "180 minutes available, 45 booked", "25.0 percent"),
    ("T40", "test_reports.ReportTests.test_reports_need_permission",
     "Clinician runs a report", "PermissionDeniedError"),
]


@dataclass
class Outcome:
    status: str = "Pass"
    message: str = ""
    milliseconds: float = 0.0
    inputs: list = field(default_factory=list)


def first_line(error):
    return str(error[1]).splitlines()[0] if str(error[1]) else error[0].__name__


class EvidenceResult(unittest.TextTestResult):
    """Normal unittest output, plus a record of every test and sub test for the report."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.outcomes = {}
        self.started = {}

    def short_id(self, test):
        return test.id().removeprefix("tests.")

    def startTest(self, test):
        super().startTest(test)
        self.outcomes[self.short_id(test)] = Outcome()
        self.started[self.short_id(test)] = time.perf_counter()

    def stopTest(self, test):
        super().stopTest(test)
        self.outcomes[self.short_id(test)].milliseconds = (time.perf_counter() - self.started[self.short_id(test)]) * 1000

    def addFailure(self, test, error):
        super().addFailure(test, error)
        self.outcomes[self.short_id(test)].status = "Fail"
        self.outcomes[self.short_id(test)].message = first_line(error)

    def addError(self, test, error):
        super().addError(test, error)
        self.outcomes[self.short_id(test)].status = "Error"
        self.outcomes[self.short_id(test)].message = first_line(error)

    def addSubTest(self, test, subtest, error):
        super().addSubTest(test, subtest, error)
        outcome = self.outcomes[self.short_id(test)]
        values = ", ".join(f"{name}={value!r}" for name, value in subtest.params.items())
        outcome.inputs.append((values, "Pass" if error is None else "Fail"))
        if error is not None:
            outcome.status = "Fail"
            outcome.message = first_line(error)


def escape(text):
    return str(text).replace("|", "\\|")


def write_report(result, seconds, started_at):
    outcomes = result.outcomes
    subtest_count = sum(len(outcome.inputs) for outcome in outcomes.values())
    passed = sum(1 for outcome in outcomes.values() if outcome.status == "Pass")
    lines = [
        "# Test report",
        "",
        "Generated by `python -m scripts.test_report` from a real run of the unittest suite.",
        "",
        "| Item | Value |",
        "|---|---|",
        f"| Run at | {started_at:%Y-%m-%d %H:%M:%S} |",
        f"| Python | {platform.python_version()} |",
        f"| SQLite | {sqlite3.sqlite_version} |",
        f"| Platform | {platform.platform()} |",
        f"| Test methods | {result.testsRun} |",
        f"| Sub tests (individual inputs) | {subtest_count} |",
        f"| Passed | {passed} |",
        f"| Failed | {len(result.failures)} |",
        f"| Errors | {len(result.errors)} |",
        f"| Total time | {seconds:.2f} s |",
        "",
        "## Key test cases",
        "",
        "| ID | Test | Input | Expected | Actual |",
        "|---|---|---|---|---|",
    ]
    for case_id, test_id, given, expected in KEY_CASES:
        outcome = outcomes.get(test_id)
        if outcome is None:
            actual = "Not run"
        elif outcome.status == "Pass":
            actual = "Pass, behaved as expected"
        else:
            actual = f"{outcome.status}: {outcome.message}"
        lines.append(f"| {case_id} | {escape(test_id.split('.')[-1])} | {escape(given)} | {escape(expected)} | {escape(actual)} |")

    lines += ["", "## All tests", ""]
    current_module = None
    for test_id, outcome in sorted(outcomes.items()):
        module, test_class, method = test_id.split(".")
        if module != current_module:
            lines += ["", f"### {module}", "", "| Class | Test | Result | Time (ms) |", "|---|---|---|---|"]
            current_module = module
        result_text = outcome.status if not outcome.message else f"{outcome.status}: {outcome.message}"
        lines.append(f"| {test_class} | {method} | {escape(result_text)} | {outcome.milliseconds:.1f} |")

    lines += ["", "## Inputs checked with subTest", ""]
    for test_id, outcome in sorted(outcomes.items()):
        if not outcome.inputs:
            continue
        lines += [f"**{test_id}**", "", "| Input | Result |", "|---|---|"]
        lines += [f"| {escape(values)} | {status} |" for values, status in outcome.inputs]
        lines.append("")

    report_file = EVIDENCE / "test_report.txt"
    report_file.write_text("\n".join(lines), encoding="utf-8")
    return report_file


def main():
    EVIDENCE.mkdir(exist_ok=True)
    started_at = datetime.now()
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"), top_level_dir=str(ROOT))
    log = io.StringIO()
    runner = unittest.TextTestRunner(stream=log, verbosity=2, resultclass=EvidenceResult)

    start = time.perf_counter()
    result = runner.run(suite)
    seconds = time.perf_counter() - start

    log_file = EVIDENCE / "test_results.txt"
    log_file.write_text(log.getvalue(), encoding="utf-8")
    report_file = write_report(result, seconds, started_at)

    print(log.getvalue())
    print(f"Saved {log_file}")
    print(f"Saved {report_file}")
    sys.exit(0 if result.wasSuccessful() else 1)


if __name__ == "__main__":
    main()
