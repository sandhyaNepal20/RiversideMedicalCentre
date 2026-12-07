from riverside.presentation.console import (
    ask,
    ask_date,
    ask_number,
    choose,
    confirm,
    heading,
    info,
    run_menu,
    show_table,
    success,
)
from riverside.presentation.patient_menu import find_patient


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
        }
        for a in appointments
    ]


class AppointmentMenu:
    def __init__(self, app):
        self.app = app

    def show(self):
        options = [("Appointments for a day", self.day_list)]
        if self.app.user.can("appointments.book"):
            options += [("Book appointment", self.book), ("Reschedule appointment", self.reschedule)]
        options += [("Change appointment status", self.change_status)]
        if self.app.user.can("appointments.book"):
            options.append(("Cancel appointment", self.cancel))
        run_menu("Appointments", options)

    def day_list(self):
        day = ask_date("Day", "today")
        appointments = self.app.appointments.day_list(self.app.user, day)
        show_table(f"Appointments on {day}", appointment_rows(appointments))

    def book(self):
        heading("Book appointment")
        patient_id = find_patient(self.app)
        if patient_id is None:
            return
        services = self.app.staff.list_services(self.app.user)
        service = choose("Service", [(f"{s.service_name} ({s.duration_minutes} min)", s) for s in services])
        professionals = self.app.staff.professionals_for_service(self.app.user, service.id)
        professional = choose("Professional", [(f"{p.full_name} ({p.role})", p) for p in professionals])
        day = ask_date("Date", "tomorrow")

        blocks = self.app.staff.availability(self.app.user, professional.id, day)
        if not blocks:
            info(f"{professional.full_name} is not working on {day}.")
            return
        info("Working hours: " + ", ".join(f"{b.start_time:%H:%M}-{b.end_time:%H:%M}" for b in blocks))
        booked = self.app.appointments.day_list(self.app.user, day, professional.id)
        taken = [f"{a.appointment_time:%H:%M}" for a in booked if a.status != "Cancelled"]
        info("Already booked: " + (", ".join(taken) or "nothing"))

        start_time = ask("Start time (HH:MM)", required=True)
        appointment = self.app.appointments.book(
            self.app.user, patient_id, professional.id, service.id, day, start_time
        )
        success(f"Booked appointment {appointment.id} on {appointment.appointment_date} at "
                f"{appointment.appointment_time:%H:%M} with {appointment.professional.full_name}.")

    def reschedule(self):
        appointment_id = ask_number("Appointment id")
        day = ask_date("New date")
        start_time = ask("New start time (HH:MM)", required=True)
        appointment = self.app.appointments.reschedule(self.app.user, appointment_id, day, start_time)
        success(f"Moved to {appointment.appointment_date} at {appointment.appointment_time:%H:%M}.")

    def change_status(self):
        appointment_id = ask_number("Appointment id")
        new_status = choose("New status", [("Completed", "Completed"), ("Did not attend", "NoShow"),
                                           ("Cancelled", "Cancelled")])
        self.app.appointments.change_status(self.app.user, appointment_id, new_status)
        success(f"Appointment {appointment_id} is now {new_status}.")

    def cancel(self):
        appointment_id = ask_number("Appointment id")
        if confirm("Cancel this appointment?"):
            self.app.appointments.cancel(self.app.user, appointment_id)
            success("Appointment cancelled.")
