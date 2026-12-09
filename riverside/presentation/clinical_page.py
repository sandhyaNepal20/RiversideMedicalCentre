from tkinter import messagebox

from riverside.presentation import widgets
from riverside.presentation.appointment_page import DayListPage
from riverside.presentation.widgets import Field, safely, success


class ClinicalPage(DayListPage):
    """Screens for clinicians: their own list and appointment outcomes."""

    list_title = "My appointments"

    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.add_button("Record appointment outcome", self.add_record)
        self.add_button("View appointment record", self.view_record)
        safely(self.day_list)()

    def open_selected(self):
        self.view_record()

    def row_actions(self):
        return super().row_actions() + [
            ("-", None),
            ("Record appointment outcome", self.add_record),
            ("View appointment record", self.view_record),
        ]

    def add_record(self):
        values = self.ask_appointment_id("Record appointment outcome", [
            Field("outcome", "Outcome", required=True),
            Field("notes", "Clinical notes"),
            Field("follow_up", "Follow-up date (YYYY-MM-DD, blank if none)", kind="date"),
        ])
        if not values:
            return
        self.app.records.add_record(
            self.user, values["appointment_id"], values["outcome"], values["notes"], values["follow_up"] or None
        )
        success("Outcome recorded.")

    def view_record(self):
        values = self.ask_appointment_id("View appointment record")
        if not values:
            return
        record = self.app.records.view_record(self.user, values["appointment_id"])
        messagebox.showinfo(
            f"Record for appointment {values['appointment_id']}",
            f"Outcome: {record.outcome}\n"
            f"Notes: {record.notes or '-'}\n"
            f"Follow-up: {record.follow_up_date or 'none'}\n"
            f"Recorded at: {record.recorded_at:%Y-%m-%d %H:%M}",
            parent=widgets.main_window,
        )
