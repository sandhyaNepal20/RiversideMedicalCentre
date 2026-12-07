from datetime import date, datetime, timedelta

from riverside.business import validation
from riverside.business.permissions import requires
from riverside.database.models import Appointment
from riverside.errors import BookingConflictError, NotFoundError, PermissionDeniedError, ValidationError

ALLOWED_STATUS_CHANGES = {
    "Scheduled": {"Completed", "Cancelled", "NoShow"},
    "Completed": set(),
    "Cancelled": set(),
    "NoShow": set(),
}


def overlaps(start, end, other_start, other_end):
    return start < other_end and other_start < end


class AppointmentService:
    def __init__(self, database, today=date.today):
        self.database = database
        self.today = today

    @requires("appointments.view")
    def get(self, user, appointment_id):
        with self.database.unit_of_work() as uow:
            appointment = uow.appointments.get_full(appointment_id)
            if appointment is None:
                raise NotFoundError(f"Appointment {appointment_id} not found.")
            return appointment

    @requires("appointments.view")
    def day_list(self, user, day, professional_id=None):
        if user.role == "clinician":
            professional_id = user.professional_id
        with self.database.unit_of_work() as uow:
            return uow.appointments.for_day(validation.parse_date(day), professional_id)

    @requires("appointments.book")
    def book(self, user, patient_id, professional_id, service_id, day, start_time):
        day = validation.parse_date(day)
        start_time = validation.parse_time(start_time)
        if day < self.today():
            raise ValidationError("Appointments cannot be booked in the past.")

        with self.database.unit_of_work() as uow:
            patient = uow.patients.get(patient_id)
            if patient is None or not patient.is_active:
                raise ValidationError("Patient not found or no longer registered.")
            professional = uow.professionals.get(professional_id)
            if professional is None or not professional.is_active:
                raise ValidationError("Healthcare professional not found or inactive.")
            service = uow.services.get(service_id)
            if service is None or not service.is_active:
                raise ValidationError("Service not found or no longer offered.")
            if not uow.professionals.provides_service(professional_id, service_id):
                raise ValidationError(f"{professional.full_name} does not provide {service.service_name}.")

            self.check_slot(uow, patient_id, professional_id, service.duration_minutes, day, start_time)

            appointment = uow.appointments.add(
                Appointment(
                    patient_id=patient_id,
                    professional_id=professional_id,
                    service_id=service_id,
                    booked_by_user_id=user.id,
                    appointment_date=day,
                    appointment_time=start_time,
                    status="Scheduled",
                )
            )
            uow.audit.record("book", user.id, user.username, "appointments", appointment.id)
            return uow.appointments.get_full(appointment.id)

    def check_slot(self, uow, patient_id, professional_id, duration, day, start_time, skip_id=None):
        """Raise an error if the time is outside working hours or clashes with another booking."""
        start = datetime.combine(day, start_time)
        end = start + timedelta(minutes=duration)

        blocks = uow.professionals.availability_on(professional_id, day)
        fits = any(
            datetime.combine(day, block.start_time) <= start and end <= datetime.combine(day, block.end_time)
            for block in blocks
        )
        if not fits:
            hours = ", ".join(f"{b.start_time:%H:%M}-{b.end_time:%H:%M}" for b in blocks) or "not working"
            raise BookingConflictError(f"Outside the professional's availability on {day} ({hours}).")

        for other in uow.appointments.active_on_day(day, professional_id=professional_id, skip_id=skip_id):
            if overlaps(start, end, other.starts_at, other.ends_at):
                raise BookingConflictError(
                    f"The professional is already booked {other.starts_at:%H:%M}-{other.ends_at:%H:%M}."
                )

        for other in uow.appointments.active_on_day(day, patient_id=patient_id, skip_id=skip_id):
            if overlaps(start, end, other.starts_at, other.ends_at):
                raise BookingConflictError(
                    f"The patient already has an appointment {other.starts_at:%H:%M}-{other.ends_at:%H:%M}."
                )

    @requires("appointments.update")
    def change_status(self, user, appointment_id, new_status):
        with self.database.unit_of_work() as uow:
            appointment = uow.appointments.get_full(appointment_id)
            if appointment is None:
                raise NotFoundError(f"Appointment {appointment_id} not found.")
            if user.role == "clinician" and appointment.professional_id != user.professional_id:
                raise PermissionDeniedError("Clinicians can only update their own appointments.")
            if new_status not in ALLOWED_STATUS_CHANGES.get(appointment.status, set()):
                raise ValidationError(f"Cannot change an appointment from {appointment.status} to {new_status}.")
            if new_status in ("Completed", "NoShow") and appointment.appointment_date > self.today():
                raise ValidationError("A future appointment cannot be marked as completed or missed.")
            if new_status == "Cancelled" and appointment.appointment_date < self.today():
                raise ValidationError("A past appointment cannot be cancelled.")

            uow.appointments.update(appointment, status=new_status, updated_at=datetime.now())
            uow.audit.record("status_change", user.id, user.username, "appointments", appointment.id, new_status)
            return appointment

    def cancel(self, user, appointment_id):
        return self.change_status(user, appointment_id, "Cancelled")

    @requires("appointments.book")
    def reschedule(self, user, appointment_id, day, start_time):
        day = validation.parse_date(day)
        start_time = validation.parse_time(start_time)
        if day < self.today():
            raise ValidationError("Appointments cannot be moved into the past.")

        with self.database.unit_of_work() as uow:
            appointment = uow.appointments.get_full(appointment_id)
            if appointment is None:
                raise NotFoundError(f"Appointment {appointment_id} not found.")
            if appointment.status != "Scheduled":
                raise ValidationError("Only scheduled appointments can be moved.")
            self.check_slot(
                uow,
                appointment.patient_id,
                appointment.professional_id,
                appointment.service.duration_minutes,
                day,
                start_time,
                skip_id=appointment.id,
            )
            old_slot = f"{appointment.appointment_date} {appointment.appointment_time:%H:%M}"
            uow.appointments.update(appointment, appointment_date=day, appointment_time=start_time,
                                    updated_at=datetime.now())
            uow.audit.record("reschedule", user.id, user.username, "appointments", appointment.id,
                             f"from {old_slot}")
            return appointment
