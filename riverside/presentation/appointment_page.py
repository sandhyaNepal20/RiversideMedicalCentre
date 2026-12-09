import tkinter as tk
from tkinter import ttk

from riverside.presentation.patient_page import pick_patient, show_patient
from datetime import date, timedelta

from riverside.presentation.widgets import (
    DatePicker,
    Field,
    Page,
    confirm,
    info,
    safely,
    success,
    to_date,
    whole_number,
)


APPOINTMENT_COLUMNS = ["id", "date", "time", "patient", "professional", "service", "status"]


def appointment_rows(appointments):
    return [
        {
            "id": a.id,
            "date": a.appointment_date,
            "time": a.appointment_time.strftime("%H:%M"),
            "patient": a.patient.full_name,
            "professional": a.professional.full_name,
            "service": a.service.service_name,
            "status": a.status,
            "patient_id": a.patient.id,
        }
        for a in appointments
    ]


class DayListPage(Page):
    """A page that starts with a date box and a list of appointments for that day."""

    list_title = "Appointments"

    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.day = tk.StringVar(value=date.today().isoformat())
        ttk.Label(self.top, text="Day:").pack(side="left")
        ttk.Button(self.top, text="<", width=3, command=safely(lambda: self.step_day(-1))).pack(side="left", padx=(6, 2))
        picker = DatePicker(self.top, self.day)
        picker.pack(side="left")
        picker.entry.bind("<Return>", safely(self.day_list))
        ttk.Button(self.top, text=">", width=3, command=safely(lambda: self.step_day(1))).pack(side="left", padx=2)
        ttk.Button(self.top, text="Today", command=safely(lambda: self.step_day(0))).pack(side="left", padx=2)
        ttk.Button(self.top, text="Show day", command=safely(self.day_list)).pack(side="left", padx=6)
        self.day.trace_add("write", lambda *_: self.after_idle(self.day_list_if_valid))

    def day_list_if_valid(self):
        """Refresh when the day box holds a full date, so half-typed dates do not show errors."""
        try:
            date.fromisoformat(to_date(self.day.get()))
        except ValueError:
            return
        safely(self.day_list)()

    def step_day(self, days):
        """Move the shown day back or forward. Zero jumps to today."""
        if days == 0:
            self.day.set(date.today().isoformat())
            return
        try:
            current = date.fromisoformat(to_date(self.day.get()))
        except ValueError:
            current = date.today()
        self.day.set((current + timedelta(days=days)).isoformat())

    def day_list(self):
        day = to_date(self.day.get())
        appointments = self.app.appointments.day_list(self.user, day)
        self.show_rows(f"{self.list_title} on {day}", appointment_rows(appointments), APPOINTMENT_COLUMNS,
                       open_action=self.open_selected, menu_actions=self.row_actions())

    def open_selected(self):
        show_patient(self, self.app, self.selected_id("patient_id"))

    def row_actions(self):
        return [
            ("View patient and history", self.open_selected),
            ("-", None),
            ("Mark completed", lambda: self.set_status(self.selected_id(), "Completed")),
            ("Mark did not attend", lambda: self.set_status(self.selected_id(), "NoShow")),
        ]

    def set_status(self, appointment_id, status):
        self.app.appointments.change_status(self.user, appointment_id, status)
        success(f"Appointment {appointment_id} is now {status}.")
        self.day_list()

    def ask_appointment_id(self, title, extra_fields=()):
        fields = [Field("appointment_id", "Appointment id", self.table.selected("id"), required=True)]
        values = self.ask(title, fields + list(extra_fields))
        if values:
            values["appointment_id"] = whole_number(values["appointment_id"], "Appointment id")
        return values


class AppointmentPage(DayListPage):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        if self.user.can("appointments.book"):
            self.add_button("Book appointment", self.book)
            self.add_button("Reschedule appointment", self.reschedule)
        self.add_button("Change appointment status", self.change_status)
        if self.user.can("appointments.book"):
            self.add_button("Cancel appointment", self.cancel)
        safely(self.day_list)()

    def row_actions(self):
        actions = super().row_actions()
        if self.user.can("appointments.book"):
            actions += [
                ("Reschedule", self.reschedule),
                ("-", None),
                ("Cancel appointment", self.cancel),
            ]
        return actions

    def book(self, patient_id=None):
        patient_id = patient_id or pick_patient(self.app, self)
        if not patient_id:
            return
        services = self.app.staff.list_services(self.user)
        values = self.ask("Book appointment", [
            Field("service", "Service", kind="choice",
                  options=[(f"{s.service_name} ({s.duration_minutes} min)", s) for s in services]),
        ])
        if not values:
            return
        service = values["service"]
        professionals = self.app.staff.professionals_for_service(self.user, service.id)
        if not professionals:
            info(f"Nobody offers {service.service_name} at the moment.")
            return
        values = self.ask("Book appointment", [
            Field("professional", "Professional", kind="choice",
                  options=[(f"{p.full_name} ({p.role})", p) for p in professionals]),
            Field("day", "Date (YYYY-MM-DD)", "tomorrow", kind="date", required=True),
        ])
        if not values:
            return
        professional = values["professional"]
        day = to_date(values["day"])

        blocks = self.app.staff.availability(self.user, professional.id, day)
        if not blocks:
            info(f"{professional.full_name} is not working on {day}.")
            return
        booked = self.app.appointments.day_list(self.user, day, professional.id)
        taken = [f"{a.appointment_time:%H:%M}" for a in booked if a.status != "Cancelled"]
        note = (f"{service.service_name} with {professional.full_name} on {day}\n"
                "Working hours: " + ", ".join(f"{b.start_time:%H:%M}-{b.end_time:%H:%M}" for b in blocks) +
                "\nAlready booked: " + (", ".join(taken) or "nothing"))
        values = self.ask("Book appointment", [Field("start_time", "Start time (HH:MM)", required=True)], note)
        if not values:
            return
        appointment = self.app.appointments.book(
            self.user, patient_id, professional.id, service.id, day, values["start_time"]
        )
        success(f"Booked appointment {appointment.id} on {appointment.appointment_date} at "
                f"{appointment.appointment_time:%H:%M} with {appointment.professional.full_name}.")
        self.day.set(str(appointment.appointment_date))
        self.day_list()

    def reschedule(self):
        values = self.ask_appointment_id("Reschedule appointment", [
            Field("day", "New date (YYYY-MM-DD)", kind="date", required=True),
            Field("start_time", "New start time (HH:MM)", required=True),
        ])
        if not values:
            return
        appointment = self.app.appointments.reschedule(
            self.user, values["appointment_id"], to_date(values["day"]), values["start_time"]
        )
        success(f"Moved to {appointment.appointment_date} at {appointment.appointment_time:%H:%M}.")
        self.day_list()

    def change_status(self):
        statuses = [("Completed", "Completed"), ("Did not attend", "NoShow"), ("Cancelled", "Cancelled")]
        values = self.ask_appointment_id("Change appointment status", [
            Field("status", "New status", kind="choice", options=statuses),
        ])
        if values:
            self.set_status(values["appointment_id"], values["status"])

    def cancel(self):
        values = self.ask_appointment_id("Cancel appointment")
        if not values or not confirm("Cancel this appointment?"):
            return
        self.app.appointments.cancel(self.user, values["appointment_id"])
        success("Appointment cancelled.")
        self.day_list()
