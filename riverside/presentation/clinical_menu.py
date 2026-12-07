from riverside.presentation.appointment_menu import appointment_rows
from riverside.presentation.console import ask, ask_date, ask_number, console, heading, run_menu, show_table, success


class ClinicalMenu:
    """Screens for clinicians: their own list and appointment outcomes."""

    def __init__(self, app):
        self.app = app

    def show(self):
        run_menu(
            "My clinic",
            [
                ("My appointments for a day", self.my_day),
                ("Record appointment outcome", self.add_record),
                ("View appointment record", self.view_record),
            ],
        )

    def my_day(self):
        day = ask_date("Day", "today")
        appointments = self.app.appointments.day_list(self.app.user, day)
        show_table(f"My appointments on {day}", appointment_rows(appointments))

    def add_record(self):
        appointment_id = ask_number("Appointment id")
        outcome = ask("Outcome", required=True)
        notes = ask("Clinical notes")
        follow_up = ask("Follow-up date (YYYY-MM-DD, blank if none)")
        self.app.records.add_record(self.app.user, appointment_id, outcome, notes, follow_up or None)
        success("Outcome recorded.")

    def view_record(self):
        appointment_id = ask_number("Appointment id")
        record = self.app.records.view_record(self.app.user, appointment_id)
        heading(f"Record for appointment {appointment_id}")
        console.print(f"Outcome: {record.outcome}")
        console.print(f"Notes: {record.notes or '-'}")
        console.print(f"Follow-up: {record.follow_up_date or 'none'}")
        console.print(f"Recorded at: {record.recorded_at:%Y-%m-%d %H:%M}")
