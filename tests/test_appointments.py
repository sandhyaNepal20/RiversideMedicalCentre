import unittest

from riverside.errors import BookingConflictError, PermissionDeniedError, ValidationError
from tests.base import TODAY, WORK_DAY, PracticeTestCase


class BookingTests(PracticeTestCase):
    def test_book_appointment(self):
        appointment = self.book("09:00")
        self.assertEqual(appointment.status, "Scheduled")
        self.assertEqual(appointment.professional.full_name, "Sarah Okafor")

    def test_cannot_book_in_the_past(self):
        with self.assertRaises(ValidationError):
            self.book("09:00", day="2029-12-31")

    def test_must_fit_inside_working_hours(self):
        for start_time in ["08:45", "11:50", "13:00"]:
            with self.subTest(start_time=start_time):
                with self.assertRaises(BookingConflictError):
                    self.book(start_time)

    def test_professional_must_offer_the_service(self):
        with self.assertRaises(ValidationError):
            self.book("09:00", service="vaccination")

    def test_overlapping_booking_for_professional_is_rejected(self):
        self.book("09:00", service="review")
        with self.assertRaises(BookingConflictError):
            self.book("09:15", patient="bob")

    def test_back_to_back_bookings_are_allowed(self):
        self.book("09:00", service="review")
        self.assertIsNotNone(self.book("09:30", patient="bob").id)

    def test_patient_cannot_be_in_two_places(self):
        self.book("09:00")
        with self.assertRaises(BookingConflictError):
            self.book("09:00", professional="nurse", service="review")

    def test_inactive_patient_cannot_be_booked(self):
        self.patients.deactivate(self.reception, self.ids["bob"])
        with self.assertRaises(ValidationError):
            self.book("09:00", patient="bob")

    def test_clinician_cannot_book(self):
        with self.assertRaises(PermissionDeniedError):
            self.appointments.book(self.doctor, self.ids["alice"], self.ids["gp"], self.ids["consultation"],
                                   WORK_DAY, "09:00")

    def test_cancelled_slot_can_be_booked_again(self):
        first = self.book("09:00")
        self.appointments.cancel(self.reception, first.id)
        self.assertNotEqual(self.book("09:00", patient="bob").id, first.id)


class StatusChangeTests(PracticeTestCase):
    def test_status_cannot_go_back_to_scheduled(self):
        appointment = self.book("09:00", day=TODAY)
        self.appointments.change_status(self.reception, appointment.id, "Completed")
        with self.assertRaises(ValidationError):
            self.appointments.change_status(self.reception, appointment.id, "Cancelled")

    def test_future_appointment_cannot_be_completed(self):
        appointment = self.book("09:00")
        with self.assertRaises(ValidationError):
            self.appointments.change_status(self.reception, appointment.id, "Completed")

    def test_clinician_updates_only_own_appointments(self):
        appointment = self.book("09:00", day=TODAY)
        with self.assertRaises(PermissionDeniedError):
            self.appointments.change_status(self.nurse, appointment.id, "NoShow")
        self.appointments.change_status(self.doctor, appointment.id, "NoShow")


class RescheduleTests(PracticeTestCase):
    def test_reschedule_checks_new_slot(self):
        first = self.book("09:00")
        self.book("10:00", patient="bob")
        with self.assertRaises(BookingConflictError):
            self.appointments.reschedule(self.reception, first.id, WORK_DAY, "10:00")
        moved = self.appointments.reschedule(self.reception, first.id, WORK_DAY, "11:00")
        self.assertEqual(moved.appointment_time.strftime("%H:%M"), "11:00")

    def test_reschedule_to_same_time_does_not_clash_with_itself(self):
        appointment = self.book("09:00")
        self.appointments.reschedule(self.reception, appointment.id, WORK_DAY, "09:00")

    def test_clinician_sees_only_own_day_list(self):
        self.book("09:00")
        self.book("09:00", patient="bob", professional="nurse", service="vaccination")
        self.assertEqual(len(self.appointments.day_list(self.reception, WORK_DAY)), 2)
        self.assertEqual(len(self.appointments.day_list(self.doctor, WORK_DAY)), 1)


if __name__ == "__main__":
    unittest.main()
