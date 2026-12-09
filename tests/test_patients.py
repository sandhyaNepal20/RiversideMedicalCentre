import unittest

from riverside.errors import PermissionDeniedError, ValidationError
from tests.base import WORK_DAY, PracticeTestCase


class PatientServiceTests(PracticeTestCase):
    def register(self, user=None, **changes):
        details = {
            "nhs_number": "9990000069",
            "first_name": "Dan",
            "last_name": "Fox",
            "date_of_birth": "1999-09-09",
            "postcode": "tw11 8aa",
            "phone": "07700 900123",
            "email": "Dan.Fox@Example.com",
        }
        details.update(changes)
        return self.patients.register(user or self.reception, **details)

    def test_receptionist_registers_patient(self):
        patient = self.register()
        self.assertIsNotNone(patient.id)
        self.assertEqual(patient.postcode, "TW11 8AA")
        self.assertEqual(patient.email, "dan.fox@example.com")

    def test_duplicate_nhs_number_gives_friendly_message(self):
        with self.assertRaises(ValidationError) as problem:
            self.register(nhs_number="9990000018")
        self.assertIn("already registered", str(problem.exception))

    def test_same_name_and_birthday_is_flagged_as_duplicate(self):
        with self.assertRaises(ValidationError) as problem:
            self.register(first_name="alice", last_name="BROWN", date_of_birth="1980-05-01")
        self.assertIn("Possible duplicate", str(problem.exception))

    def test_future_date_of_birth_is_rejected(self):
        with self.assertRaises(ValidationError):
            self.register(date_of_birth="2031-01-01")

    def test_clinician_cannot_register_patients(self):
        with self.assertRaises(PermissionDeniedError):
            self.register(user=self.doctor)

    def test_only_contact_fields_can_be_updated(self):
        with self.assertRaises(ValidationError):
            self.patients.update_contact(self.reception, self.ids["alice"], nhs_number="1")

    def test_update_contact_details(self):
        patient = self.patients.update_contact(self.reception, self.ids["alice"], phone="07700 900555",
                                               city="Twickenham")
        self.assertEqual(patient.phone, "07700900555")
        self.assertEqual(patient.city, "Twickenham")

    def test_deactivating_patient_cancels_future_appointments(self):
        self.book("09:00")
        cancelled = self.patients.deactivate(self.reception, self.ids["alice"])
        self.assertEqual(cancelled, 1)
        self.assertEqual(self.appointments.day_list(self.reception, WORK_DAY)[0].status, "Cancelled")

    def test_patient_with_history_cannot_be_deleted(self):
        self.book("09:00")
        with self.assertRaises(ValidationError):
            self.patients.delete(self.admin, self.ids["alice"])

    def test_admin_deletes_patient_without_history(self):
        self.patients.delete(self.admin, self.ids["bob"])
        self.assertEqual(self.patients.search(self.admin, "Green", include_inactive=True), [])

    def test_receptionist_cannot_delete(self):
        with self.assertRaises(PermissionDeniedError):
            self.patients.delete(self.reception, self.ids["bob"])

    def test_short_search_is_rejected(self):
        with self.assertRaises(ValidationError):
            self.patients.search(self.reception, "a")


if __name__ == "__main__":
    unittest.main()
