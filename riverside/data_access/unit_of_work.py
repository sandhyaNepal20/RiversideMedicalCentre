from sqlalchemy.exc import IntegrityError, OperationalError

from riverside.data_access.repositories import (
    AppointmentRepository,
    AuditRepository,
    PatientRepository,
    ProfessionalRepository,
    RecordRepository,
    ServiceRepository,
    UserRepository,
)
from riverside.data_access.report_queries import ReportQueries
from riverside.errors import DataIntegrityError, DatabaseUnavailableError

FRIENDLY_MESSAGES = {
    "appointments.professional_id, appointments.appointment_date, appointments.appointment_time":
        "That professional already has an appointment at this time.",
    "patients.nhs_number": "A patient with this NHS number already exists.",
    "patients.email": "Another patient already uses this email address.",
    "users.username": "That username is already taken.",
    "users.professional_id": "This professional already has a user account.",
    "appointment_records.appointment_id": "This appointment already has a record.",
    "services.service_name": "A service with this name already exists.",
    "specialisms.name": "That specialism already exists.",
}


def explain_integrity_error(error):
    """Turn a raw SQLite constraint message into something a receptionist can understand."""
    message = str(error.orig)
    if message.startswith("UNIQUE constraint failed:"):
        columns = message.split(":", 1)[1].strip()
        return DataIntegrityError(FRIENDLY_MESSAGES.get(columns, f"Duplicate value for {columns}."), columns)
    if message.startswith("FOREIGN KEY constraint failed"):
        return DataIntegrityError(
            "This change would break a link between records (for example deleting a patient who has appointments).",
            "foreign_key",
        )
    if message.startswith("CHECK constraint failed:"):
        name = message.split(":", 1)[1].strip()
        return DataIntegrityError(f"The value breaks the database rule '{name}'.", name)
    if message.startswith("NOT NULL constraint failed:"):
        column = message.split(":", 1)[1].strip()
        return DataIntegrityError(f"{column} is required.", column)
    return DataIntegrityError(message)


class UnitOfWork:
    """One database transaction with all repositories sharing the same session."""

    def __init__(self, make_session):
        self.make_session = make_session

    def __enter__(self):
        self.session = self.make_session()
        self.patients = PatientRepository(self.session)
        self.professionals = ProfessionalRepository(self.session)
        self.services = ServiceRepository(self.session)
        self.appointments = AppointmentRepository(self.session)
        self.records = RecordRepository(self.session)
        self.users = UserRepository(self.session)
        self.audit = AuditRepository(self.session)
        self.reports = ReportQueries(self.session)
        return self

    def __exit__(self, error_type, error, traceback):
        try:
            if error_type is None:
                self.session.commit()
            else:
                self.session.rollback()
        except IntegrityError as commit_error:
            self.session.rollback()
            raise explain_integrity_error(commit_error) from commit_error
        except OperationalError as commit_error:
            self.session.rollback()
            raise DatabaseUnavailableError("The database could not be reached. Please try again.") from commit_error
        finally:
            self.session.close()

        if isinstance(error, IntegrityError):
            raise explain_integrity_error(error) from error
        if isinstance(error, OperationalError):
            raise DatabaseUnavailableError("The database could not be reached. Please try again.") from error
        return False
