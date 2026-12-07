from datetime import date, timedelta

from riverside.database.models import APPOINTMENT_STATUSES
from riverside.presentation.console import ask_date, ask_number, choose, run_menu, show_table


class ReportMenu:
    def __init__(self, app):
        self.app = app

    def show(self):
        run_menu(
            "Reports",
            [
                ("Daily schedule", self.daily_schedule),
                ("Appointments by status", self.by_status),
                ("Professional workload", self.workload),
                ("Service summary", self.service_summary),
                ("Professional utilization", self.utilization),
                ("Busiest days", self.busy_days),
                ("Patients who often miss appointments", self.frequent_no_shows),
                ("Missed appointment rate by service", self.no_show_rate),
                ("Monthly trend", self.monthly_trend),
                ("Top professionals each month", self.top_professionals),
                ("Patients not seen recently", self.not_seen),
                ("Overdue follow-ups", self.overdue_follow_ups),
                ("Patients by age band", self.age_bands),
            ],
        )

    def ask_range(self):
        default_from = (date.today() - timedelta(days=30)).isoformat()
        return ask_date("From", default_from), ask_date("To", "today")

    def daily_schedule(self):
        day = ask_date("Day", "today")
        show_table(f"Schedule for {day}", self.app.reports.daily_schedule(self.app.user, day))

    def by_status(self):
        status = choose("Status", [(s, s) for s in APPOINTMENT_STATUSES])
        date_from, date_to = self.ask_range()
        show_table(f"{status} appointments",
                   self.app.reports.appointments_by_status(self.app.user, status, date_from, date_to))

    def workload(self):
        date_from, date_to = self.ask_range()
        show_table("Workload", self.app.reports.professional_workload(self.app.user, date_from, date_to))

    def service_summary(self):
        date_from, date_to = self.ask_range()
        show_table("Services", self.app.reports.service_summary(self.app.user, date_from, date_to))

    def utilization(self):
        date_from, date_to = self.ask_range()
        show_table("Utilization", self.app.reports.utilization(self.app.user, date_from, date_to))

    def busy_days(self):
        minimum = ask_number("Minimum appointments in a day", 100)
        show_table("Busiest days", self.app.reports.busy_days(self.app.user, minimum))

    def frequent_no_shows(self):
        minimum = ask_number("Minimum missed appointments", 3)
        show_table("Frequent no-shows", self.app.reports.frequent_no_shows(self.app.user, minimum))

    def no_show_rate(self):
        show_table("No-show rate", self.app.reports.no_show_rate_by_service(self.app.user))

    def monthly_trend(self):
        show_table("Monthly trend", self.app.reports.monthly_trend(self.app.user))

    def top_professionals(self):
        top = ask_number("How many per month", 3)
        show_table("Top professionals", self.app.reports.top_professionals_by_month(self.app.user, top))

    def not_seen(self):
        months = ask_number("Not seen for how many months", 6)
        show_table("Patients not seen", self.app.reports.patients_not_seen(self.app.user, months))

    def overdue_follow_ups(self):
        show_table("Overdue follow-ups", self.app.reports.overdue_follow_ups(self.app.user))

    def age_bands(self):
        show_table("Patients by age band", self.app.reports.age_bands(self.app.user))
