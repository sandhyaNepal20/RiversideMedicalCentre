from datetime import date, timedelta

from riverside.business import validation
from riverside.business.permissions import requires
from riverside.database.models import APPOINTMENT_STATUSES
from riverside.errors import ValidationError


class ReportService:
    """Summaries for the practice. Each report checks permission before running."""

    def __init__(self, database, today=date.today):
        self.database = database
        self.today = today

    @requires("reports.view")
    def run(self, user, report_name, **params):
        with self.database.unit_of_work() as uow:
            report = getattr(uow.reports, report_name)
            return report(**params)

    def date_range(self, date_from, date_to):
        date_from = validation.parse_date(date_from, "From date")
        date_to = validation.parse_date(date_to, "To date")
        if date_from > date_to:
            raise ValidationError("From date must be before to date.")
        return date_from, date_to

    def daily_schedule(self, user, day):
        return self.run(user, "daily_schedule", day=validation.parse_date(day))

    def appointments_by_status(self, user, status, date_from, date_to):
        if status not in APPOINTMENT_STATUSES:
            raise ValidationError(f"Status must be one of: {', '.join(APPOINTMENT_STATUSES)}.")
        date_from, date_to = self.date_range(date_from, date_to)
        return self.run(user, "appointments_by_status", status=status, date_from=date_from, date_to=date_to)

    def professional_workload(self, user, date_from, date_to):
        date_from, date_to = self.date_range(date_from, date_to)
        return self.run(user, "professional_workload", date_from=date_from, date_to=date_to)

    def service_summary(self, user, date_from, date_to):
        date_from, date_to = self.date_range(date_from, date_to)
        return self.run(user, "service_summary", date_from=date_from, date_to=date_to)

    def utilization(self, user, date_from, date_to):
        date_from, date_to = self.date_range(date_from, date_to)
        return self.run(user, "utilization", date_from=date_from, date_to=date_to)

    def busy_days(self, user, minimum=40):
        return self.run(user, "busy_days", minimum=minimum)

    def frequent_no_shows(self, user, minimum=3):
        return self.run(user, "frequent_no_shows", minimum=minimum)

    def no_show_rate_by_service(self, user):
        return self.run(user, "no_show_rate_by_service")

    def monthly_trend(self, user):
        return self.run(user, "monthly_trend")

    def top_professionals_by_month(self, user, top=3):
        return self.run(user, "top_professionals_by_month", top=top)

    def patients_not_seen(self, user, months=6):
        since = self.today() - timedelta(days=months * 30)
        return self.run(user, "patients_not_seen_since", since=since)

    def overdue_follow_ups(self, user):
        return self.run(user, "overdue_follow_ups", today=self.today())

    def age_bands(self, user):
        return self.run(user, "age_bands", today=self.today())
