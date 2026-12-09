import unittest
from datetime import date

from riverside.errors import PermissionDeniedError, ValidationError
from tests.base import TODAY, WORK_DAY, PracticeTestCase


class ReportTests(PracticeTestCase):
    """Today: one completed, one missed and one cancelled appointment. One more booked next week."""

    def setUp(self):
        super().setUp()
        first = self.book("09:00", day=TODAY)
        second = self.book("09:30", patient="bob", service="review", day=TODAY)
        third = self.book("10:00", professional="nurse", service="vaccination", day=TODAY)
        self.book("09:00", patient="bob", professional="nurse", service="review")
        self.appointments.change_status(self.reception, first.id, "Completed")
        self.appointments.change_status(self.reception, second.id, "NoShow")
        self.appointments.change_status(self.reception, third.id, "Cancelled")
        self.records.add_record(self.doctor, first.id, "Seen", None, "2030-01-08")

    def find(self, rows, **match):
        return next(row for row in rows if all(row[key] == value for key, value in match.items()))

    def test_daily_schedule_joins_tables_and_sorts_by_time(self):
        rows = self.reports.daily_schedule(self.reception, TODAY)
        self.assertEqual([row["time"] for row in rows], ["09:00", "09:30", "10:00"])
        self.assertEqual(rows[0]["patient"], "Alice Brown")
        self.assertEqual(rows[0]["professional"], "Sarah Okafor")

    def test_appointments_by_status_filters(self):
        rows = self.reports.appointments_by_status(self.reception, "NoShow", TODAY, TODAY)
        self.assertEqual([row["patient"] for row in rows], ["Bob Green"])

    def test_workload_counts_and_sums(self):
        rows = self.reports.professional_workload(self.reception, TODAY, TODAY)
        gp = self.find(rows, professional="Sarah Okafor")
        self.assertEqual(gp["appointments"], 2)
        self.assertEqual(gp["booked_minutes"], 45)

    def test_service_summary_aggregates(self):
        rows = self.reports.service_summary(self.reception, TODAY, WORK_DAY)
        review = self.find(rows, service="Chronic Disease Review")
        self.assertEqual(review["appointments"], 2)
        self.assertEqual(review["first_appointment"], TODAY.isoformat())
        self.assertEqual(review["last_appointment"], WORK_DAY.isoformat())

    def test_busy_days_uses_having(self):
        rows = self.reports.busy_days(self.reception, minimum=2)
        self.assertEqual([row["day"] for row in rows], [TODAY.isoformat()])

    def test_no_show_rate_by_service(self):
        rows = self.reports.no_show_rate_by_service(self.reception)
        self.assertEqual(self.find(rows, service="Chronic Disease Review")["no_show_percent"], 100.0)

    def test_monthly_trend_running_total(self):
        rows = self.reports.monthly_trend(self.reception)
        self.assertEqual(rows[0]["month"], "2030-01")
        self.assertEqual(rows[-1]["running_total"], 4)

    def test_top_professionals_ranking(self):
        rows = self.reports.top_professionals_by_month(self.reception, top=1)
        self.assertEqual(rows, [{"month": "2030-01", "position": 1, "professional": "Sarah Okafor", "completed": 1}])

    def test_overdue_follow_up_found(self):
        with self.database.unit_of_work() as uow:
            rows = uow.reports.overdue_follow_ups(date(2030, 1, 10))
        self.assertEqual([row["patient"] for row in rows], ["Alice Brown"])

    def test_utilization(self):
        rows = self.reports.utilization(self.reception, TODAY, TODAY)
        gp = self.find(rows, professional="Sarah Okafor")
        self.assertEqual(gp["available_minutes"], 180)
        self.assertEqual(gp["booked_minutes"], 45)
        self.assertEqual(gp["percent_used"], 25.0)

    def test_age_bands(self):
        self.assertEqual(self.reports.age_bands(self.reception), [{"age_band": "40-64", "patients": 2}])

    def test_patients_not_seen(self):
        self.assertEqual(self.reports.patients_not_seen(self.reception, months=1), [])

    def test_reports_need_permission(self):
        with self.assertRaises(PermissionDeniedError):
            self.reports.monthly_trend(self.doctor)

    def test_date_range_must_be_in_order(self):
        with self.assertRaises(ValidationError):
            self.reports.professional_workload(self.reception, WORK_DAY, TODAY)


if __name__ == "__main__":
    unittest.main()
