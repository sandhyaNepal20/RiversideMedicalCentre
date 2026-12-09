from datetime import date, timedelta

from riverside.database.models import APPOINTMENT_STATUSES
from riverside.presentation.widgets import Field, Page, to_date, whole_number


class ReportPage(Page):
    buttons_per_row = 4

    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.add_button("Daily schedule", self.daily_schedule)
        self.add_button("Appointments by status", self.by_status)
        self.add_button("Professional workload", self.workload)
        self.add_button("Service summary", self.service_summary)
        self.add_button("Professional utilization", self.utilization)
        self.add_button("Busiest days", self.busy_days)
        self.add_button("Patients who often miss appointments", self.frequent_no_shows)
        self.add_button("Missed appointment rate by service", self.no_show_rate)
        self.add_button("Monthly trend", self.monthly_trend)
        self.add_button("Top professionals each month", self.top_professionals)
        self.add_button("Patients not seen recently", self.not_seen)
        self.add_button("Overdue follow-ups", self.overdue_follow_ups)
        self.add_button("Patients by age band", self.age_bands)
        self.show_rows("Choose a report", [])

    def range_fields(self):
        default_from = (date.today() - timedelta(days=30)).isoformat()
        return [
            Field("date_from", "From (YYYY-MM-DD)", default_from, kind="date", required=True),
            Field("date_to", "To (YYYY-MM-DD)", "today", kind="date", required=True),
        ]

    def ask_range(self, title):
        values = self.ask(title, self.range_fields())
        if not values:
            return None
        return to_date(values["date_from"]), to_date(values["date_to"])

    def ask_number(self, title, label, default):
        values = self.ask(title, [Field("number", label, default, required=True)])
        return values and whole_number(values["number"], label)

    def daily_schedule(self):
        values = self.ask("Daily schedule", [Field("day", "Day (YYYY-MM-DD)", "today", kind="date", required=True)])
        if not values:
            return
        day = to_date(values["day"])
        self.show_rows(f"Schedule for {day}", self.app.reports.daily_schedule(self.user, day))

    def by_status(self):
        fields = [Field("status", "Status", kind="choice", options=[(s, s) for s in APPOINTMENT_STATUSES])]
        values = self.ask("Appointments by status", fields + self.range_fields())
        if not values:
            return
        rows = self.app.reports.appointments_by_status(
            self.user, values["status"], to_date(values["date_from"]), to_date(values["date_to"])
        )
        self.show_rows(f"{values['status']} appointments", rows)

    def workload(self):
        dates = self.ask_range("Professional workload")
        if dates:
            self.show_rows("Workload", self.app.reports.professional_workload(self.user, *dates))

    def service_summary(self):
        dates = self.ask_range("Service summary")
        if dates:
            self.show_rows("Services", self.app.reports.service_summary(self.user, *dates))

    def utilization(self):
        dates = self.ask_range("Professional utilization")
        if dates:
            self.show_rows("Utilization", self.app.reports.utilization(self.user, *dates))

    def busy_days(self):
        minimum = self.ask_number("Busiest days", "Minimum appointments in a day", 100)
        if minimum is not None:
            self.show_rows("Busiest days", self.app.reports.busy_days(self.user, minimum))

    def frequent_no_shows(self):
        minimum = self.ask_number("Frequent no-shows", "Minimum missed appointments", 3)
        if minimum is not None:
            self.show_rows("Frequent no-shows", self.app.reports.frequent_no_shows(self.user, minimum))

    def no_show_rate(self):
        self.show_rows("No-show rate", self.app.reports.no_show_rate_by_service(self.user))

    def monthly_trend(self):
        self.show_rows("Monthly trend", self.app.reports.monthly_trend(self.user))

    def top_professionals(self):
        top = self.ask_number("Top professionals", "How many per month", 3)
        if top is not None:
            self.show_rows("Top professionals", self.app.reports.top_professionals_by_month(self.user, top))

    def not_seen(self):
        months = self.ask_number("Patients not seen", "Not seen for how many months", 6)
        if months is not None:
            self.show_rows("Patients not seen", self.app.reports.patients_not_seen(self.user, months))

    def overdue_follow_ups(self):
        self.show_rows("Overdue follow-ups", self.app.reports.overdue_follow_ups(self.user))

    def age_bands(self):
        self.show_rows("Patients by age band", self.app.reports.age_bands(self.user))
