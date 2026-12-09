import unittest

from riverside.errors import PermissionDeniedError, ValidationError
from tests.base import TODAY, PracticeTestCase


class RecordServiceTests(PracticeTestCase):
    def setUp(self):
        super().setUp()
        self.completed = self.book("09:00", day=TODAY)
        self.appointments.change_status(self.reception, self.completed.id, "Completed")

    def test_clinician_records_outcome(self):
        record = self.records.add_record(self.doctor, self.completed.id, "Prescription issued", "Review in 2 weeks",
                                         "2030-01-21")
        self.assertTrue(record.follow_up_required)

    def test_record_only_for_completed_appointment(self):
        appointment = self.book("10:00", day=TODAY)
        with self.assertRaises(ValidationError):
            self.records.add_record(self.doctor, appointment.id, "Seen")

    def test_other_clinician_cannot_write_record(self):
        with self.assertRaises(PermissionDeniedError):
            self.records.add_record(self.nurse, self.completed.id, "Seen")

    def test_receptionist_cannot_write_or_read_records(self):
        with self.assertRaises(PermissionDeniedError):
            self.records.add_record(self.reception, self.completed.id, "Seen")
        with self.assertRaises(PermissionDeniedError):
            self.records.view_record(self.reception, self.completed.id)

    def test_follow_up_must_be_after_appointment(self):
        with self.assertRaises(ValidationError):
            self.records.add_record(self.doctor, self.completed.id, "Seen", None, "2030-01-01")

    def test_second_record_is_rejected(self):
        self.records.add_record(self.doctor, self.completed.id, "Seen")
        with self.assertRaises(ValidationError):
            self.records.add_record(self.doctor, self.completed.id, "Seen again")

    def test_notes_hidden_from_receptionist_in_history(self):
        self.records.add_record(self.doctor, self.completed.id, "Seen", "Private note")
        reception_view = self.patients.history(self.reception, self.ids["alice"])
        doctor_view = self.patients.history(self.doctor, self.ids["alice"])
        self.assertEqual(reception_view[0]["outcome"], "Seen")
        self.assertEqual(reception_view[0]["notes"], "")
        self.assertEqual(doctor_view[0]["notes"], "Private note")

    def test_viewing_record_is_audited(self):
        self.records.add_record(self.doctor, self.completed.id, "Seen")
        self.records.view_record(self.doctor, self.completed.id)
        latest = self.auth.recent_activity(self.admin, 1)[0]
        self.assertEqual((latest.action, latest.table_name, latest.username),
                         ("view", "appointment_records", "sokafor"))


if __name__ == "__main__":
    unittest.main()
