from datetime import date

from riverside.business import validation
from riverside.business.permissions import requires
from riverside.database.models import AppointmentRecord
from riverside.errors import NotFoundError, PermissionDeniedError, ValidationError


class RecordService:
    """Appointment outcomes and clinical notes. Only clinicians can read or write these."""

    def __init__(self, database, today=date.today):
        self.database = database
        self.today = today

    @requires("records.write")
    def add_record(self, user, appointment_id, outcome, notes=None, follow_up_date=None):
        outcome = validation.clean_text(outcome, "Outcome", 255, required=True)
        notes = validation.clean_text(notes, "Notes", 2000)
        if follow_up_date:
            follow_up_date = validation.parse_date(follow_up_date, "Follow-up date")

        with self.database.unit_of_work() as uow:
            appointment = uow.appointments.get_full(appointment_id)
            if appointment is None:
                raise NotFoundError(f"Appointment {appointment_id} not found.")
            if appointment.professional_id != user.professional_id:
                raise PermissionDeniedError("You can only record outcomes for your own appointments.")
            if appointment.status != "Completed":
                raise ValidationError("Outcomes can only be recorded for completed appointments.")
            if appointment.record is not None:
                raise ValidationError("This appointment already has a record.")
            if follow_up_date and follow_up_date <= appointment.appointment_date:
                raise ValidationError("Follow-up date must be after the appointment date.")

            record = uow.records.add(
                AppointmentRecord(
                    appointment_id=appointment_id,
                    outcome=outcome,
                    notes=notes,
                    follow_up_required=follow_up_date is not None,
                    follow_up_date=follow_up_date,
                    recorded_by_user_id=user.id,
                )
            )
            uow.audit.record("create", user.id, user.username, "appointment_records", record.id)
            return record

    @requires("records.view")
    def view_record(self, user, appointment_id):
        with self.database.unit_of_work() as uow:
            record = uow.records.for_appointment(appointment_id)
            if record is None:
                raise NotFoundError("No record has been written for this appointment yet.")
            uow.audit.record("view", user.id, user.username, "appointment_records", record.id)
            return record
