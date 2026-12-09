"""These tests skip the business layer and write straight to the database to prove SQLite enforces the rules."""

import unittest
from datetime import date, time

from sqlalchemy import text

from riverside.database.models import Appointment, AppointmentRecord, Patient, ProfessionalAvailability, User
from riverside.errors import DataIntegrityError
from tests.base import WORK_DAY, PracticeTestCase


class DatabaseConstraintTests(PracticeTestCase):
    def make_appointment(self, **changes):
        values = {
            "patient_id": self.ids["alice"],
            "professional_id": self.ids["gp"],
            "service_id": self.ids["consultation"],
            "booked_by_user_id": self.admin.id,
            "appointment_date": WORK_DAY,
            "appointment_time": time(9, 0),
            "status": "Scheduled",
        }
        values.update(changes)
        return Appointment(**values)

    def save_appointment(self, **changes):
        with self.database.unit_of_work() as uow:
            return uow.appointments.add(self.make_appointment(**changes))

    def test_foreign_keys_are_switched_on(self):
        with self.database.engine.connect() as connection:
            self.assertEqual(connection.execute(text("PRAGMA foreign_keys")).scalar(), 1)

    def test_appointment_for_missing_patient_is_rejected(self):
        with self.assertRaises(DataIntegrityError):
            self.save_appointment(patient_id=9999)

    def test_unknown_status_is_rejected(self):
        with self.assertRaises(DataIntegrityError) as problem:
            self.save_appointment(status="Maybe")
        self.assertIn("status_allowed", str(problem.exception))

    def test_professional_cannot_be_given_service_they_do_not_offer(self):
        with self.assertRaises(DataIntegrityError):
            self.save_appointment(service_id=self.ids["vaccination"])

    def test_same_slot_cannot_be_booked_twice(self):
        self.save_appointment()
        with self.assertRaises(DataIntegrityError) as problem:
            self.save_appointment(patient_id=self.ids["bob"])
        self.assertIn("already has an appointment", str(problem.exception))

    def test_cancelled_slot_can_be_reused(self):
        self.save_appointment(status="Cancelled")
        self.save_appointment(patient_id=self.ids["bob"])

    def test_duplicate_nhs_number_is_rejected(self):
        with self.assertRaises(DataIntegrityError) as problem:
            with self.database.unit_of_work() as uow:
                uow.patients.add(Patient(nhs_number="9990000018", first_name="Copy", last_name="Patient",
                                         date_of_birth=date(1990, 1, 1), registration_date=date(2020, 1, 1)))
        self.assertIn("NHS number", str(problem.exception))

    def test_bad_nhs_number_format_is_rejected(self):
        with self.assertRaises(DataIntegrityError):
            with self.database.unit_of_work() as uow:
                uow.patients.add(Patient(nhs_number="12AB", first_name="A", last_name="B",
                                         date_of_birth=date(1990, 1, 1), registration_date=date(2020, 1, 1)))

    def test_registration_before_birth_is_rejected(self):
        with self.assertRaises(DataIntegrityError):
            with self.database.unit_of_work() as uow:
                uow.patients.add(Patient(nhs_number="9990000034", first_name="A", last_name="B",
                                         date_of_birth=date(2000, 1, 1), registration_date=date(1999, 1, 1)))

    def test_invalid_date_text_is_rejected(self):
        with self.assertRaises(DataIntegrityError):
            with self.database.unit_of_work() as uow:
                uow.session.execute(text(
                    "INSERT INTO patients (nhs_number, first_name, last_name, date_of_birth, registration_date) "
                    "VALUES ('9990000042', 'A', 'B', '1990-13-45', '2020-01-01')"
                ))

    def test_availability_must_end_after_it_starts(self):
        with self.assertRaises(DataIntegrityError):
            with self.database.unit_of_work() as uow:
                uow.professionals.add_availability(ProfessionalAvailability(
                    professional_id=self.ids["gp"], available_date=WORK_DAY,
                    start_time=time(14, 0), end_time=time(13, 0)))

    def test_clinician_account_needs_a_professional(self):
        with self.assertRaises(DataIntegrityError):
            with self.database.unit_of_work() as uow:
                uow.users.add(User(username="nobody", password_hash="x", role="clinician"))

    def test_only_one_record_per_appointment(self):
        appointment = self.save_appointment(status="Completed")
        with self.database.unit_of_work() as uow:
            uow.records.add(AppointmentRecord(appointment_id=appointment.id, outcome="Seen",
                                              recorded_by_user_id=self.admin.id))
        with self.assertRaises(DataIntegrityError):
            with self.database.unit_of_work() as uow:
                uow.records.add(AppointmentRecord(appointment_id=appointment.id, outcome="Again",
                                                  recorded_by_user_id=self.admin.id))

    def test_patient_with_appointments_cannot_be_deleted(self):
        self.save_appointment()
        with self.assertRaises(DataIntegrityError) as problem:
            with self.database.unit_of_work() as uow:
                uow.patients.delete(uow.patients.get(self.ids["alice"]))
        self.assertEqual(problem.exception.constraint, "foreign_key")

    def test_failed_transaction_leaves_nothing_behind(self):
        with self.assertRaises(DataIntegrityError):
            with self.database.unit_of_work() as uow:
                uow.appointments.add(self.make_appointment())
                uow.appointments.add(self.make_appointment(status="Maybe"))
        with self.database.unit_of_work() as uow:
            self.assertEqual(uow.appointments.list_all(), [])


if __name__ == "__main__":
    unittest.main()
