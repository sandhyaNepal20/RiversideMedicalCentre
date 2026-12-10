from sqlalchemy import delete, exists, func, insert, or_, select
from sqlalchemy.orm import joinedload, selectinload

from riverside.database.models import (
    Appointment,
    AppointmentRecord,
    AuditLog,
    HealthcareProfessional,
    Patient,
    ProfessionalAvailability,
    Service,
    Specialism,
    User,
    professional_services,
)


class BaseRepository:
    """Shared create, read, update and delete methods."""

    model = None

    def __init__(self, session):
        self.session = session

    def get(self, record_id):
        return self.session.get(self.model, record_id)

    def list_all(self):
        return list(self.session.scalars(select(self.model).order_by(self.model.id)))

    def add(self, record):
        self.session.add(record)
        self.session.flush()
        return record

    def update(self, record, **changes):
        for field, value in changes.items():
            if not hasattr(record, field):
                raise AttributeError(f"{self.model.__name__} has no field '{field}'")
            setattr(record, field, value)
        self.session.flush()
        return record

    def delete(self, record):
        self.session.delete(record)
        self.session.flush()


class PatientRepository(BaseRepository):
    model = Patient

    def get_by_nhs_number(self, nhs_number):
        return self.session.scalar(select(Patient).where(Patient.nhs_number == nhs_number))

    def find_same_person(self, first_name, last_name, date_of_birth):
        query = select(Patient).where(
            Patient.first_name.ilike(first_name),
            Patient.last_name.ilike(last_name),
            Patient.date_of_birth == date_of_birth,
        )
        return self.session.scalar(query)

    def search(self, term, include_inactive=False, limit=50):
        pattern = f"%{term.strip()}%"
        query = select(Patient).where(
            or_(
                Patient.first_name.ilike(pattern),
                Patient.last_name.ilike(pattern),
                Patient.postcode.ilike(pattern),
                Patient.nhs_number == term.replace(" ", ""),
            )
        )
        if not include_inactive:
            query = query.where(Patient.is_active.is_(True))
        query = query.order_by(Patient.last_name, Patient.first_name).limit(limit)
        return list(self.session.scalars(query))

    def count(self, include_inactive=False):
        query = select(func.count(Patient.id))
        if not include_inactive:
            query = query.where(Patient.is_active.is_(True))
        return self.session.scalar(query)

    def has_appointments(self, patient_id):
        return self.session.scalar(select(exists().where(Appointment.patient_id == patient_id)))

    def appointment_history(self, patient_id):
        query = (
            select(Appointment)
            .where(Appointment.patient_id == patient_id)
            .options(
                joinedload(Appointment.professional),
                joinedload(Appointment.service),
                joinedload(Appointment.record),
            )
            .order_by(Appointment.appointment_date.desc(), Appointment.appointment_time.desc())
        )
        return list(self.session.scalars(query))


class ServiceRepository(BaseRepository):
    model = Service

    def list_services(self, active_only=True):
        query = select(Service).order_by(Service.service_name)
        if active_only:
            query = query.where(Service.is_active.is_(True))
        return list(self.session.scalars(query))


class ProfessionalRepository(BaseRepository):
    model = HealthcareProfessional

    def get_with_details(self, professional_id):
        query = (
            select(HealthcareProfessional)
            .where(HealthcareProfessional.id == professional_id)
            .options(selectinload(HealthcareProfessional.specialisms), selectinload(HealthcareProfessional.services))
        )
        return self.session.scalar(query)

    def list_professionals(self, active_only=True):
        query = (
            select(HealthcareProfessional)
            .options(selectinload(HealthcareProfessional.specialisms), selectinload(HealthcareProfessional.services))
            .order_by(HealthcareProfessional.last_name, HealthcareProfessional.first_name)
        )
        if active_only:
            query = query.where(HealthcareProfessional.is_active.is_(True))
        return list(self.session.scalars(query))

    def providing_service(self, service_id):
        query = (
            select(HealthcareProfessional)
            .join(professional_services)
            .where(professional_services.c.service_id == service_id, HealthcareProfessional.is_active.is_(True))
            .order_by(HealthcareProfessional.last_name)
        )
        return list(self.session.scalars(query))

    def provides_service(self, professional_id, service_id):
        query = select(
            exists().where(
                professional_services.c.professional_id == professional_id,
                professional_services.c.service_id == service_id,
            )
        )
        return self.session.scalar(query)

    def add_service(self, professional_id, service_id):
        self.session.execute(insert(professional_services).values(professional_id=professional_id, service_id=service_id))
        self.session.flush()

    def remove_service(self, professional_id, service_id):
        self.session.execute(
            delete(professional_services).where(
                professional_services.c.professional_id == professional_id,
                professional_services.c.service_id == service_id,
            )
        )
        self.session.flush()

    def get_specialism(self, name):
        return self.session.scalar(select(Specialism).where(Specialism.name.ilike(name)))

    def availability_on(self, professional_id, day):
        query = (
            select(ProfessionalAvailability)
            .where(
                ProfessionalAvailability.professional_id == professional_id,
                ProfessionalAvailability.available_date == day,
            )
            .order_by(ProfessionalAvailability.start_time)
        )
        return list(self.session.scalars(query))

    def add_availability(self, block):
        self.session.add(block)
        self.session.flush()
        return block


class AppointmentRepository(BaseRepository):
    model = Appointment

    def get_full(self, appointment_id):
        query = (
            select(Appointment)
            .where(Appointment.id == appointment_id)
            .options(
                joinedload(Appointment.patient),
                joinedload(Appointment.professional),
                joinedload(Appointment.service),
                joinedload(Appointment.record),
            )
            .execution_options(populate_existing=True)
        )
        return self.session.scalar(query)

    def for_day(self, day, professional_id=None):
        query = (
            select(Appointment)
            .where(Appointment.appointment_date == day)
            .options(
                joinedload(Appointment.patient),
                joinedload(Appointment.professional),
                joinedload(Appointment.service),
                joinedload(Appointment.record),
            )
            .order_by(Appointment.appointment_time)
        )
        if professional_id is not None:
            query = query.where(Appointment.professional_id == professional_id)
        return list(self.session.scalars(query))

    def active_on_day(self, day, professional_id=None, patient_id=None, skip_id=None):
        """Appointments on a day that are not cancelled, used for clash checks."""
        query = (
            select(Appointment)
            .where(Appointment.appointment_date == day, Appointment.status != "Cancelled")
            .options(joinedload(Appointment.service))
        )
        if professional_id is not None:
            query = query.where(Appointment.professional_id == professional_id)
        if patient_id is not None:
            query = query.where(Appointment.patient_id == patient_id)
        if skip_id is not None:
            query = query.where(Appointment.id != skip_id)
        return list(self.session.scalars(query))

    def future_scheduled_for_patient(self, patient_id, today):
        query = select(Appointment).where(
            Appointment.patient_id == patient_id,
            Appointment.status == "Scheduled",
            Appointment.appointment_date >= today,
        )
        return list(self.session.scalars(query))


class RecordRepository(BaseRepository):
    model = AppointmentRecord

    def for_appointment(self, appointment_id):
        return self.session.scalar(select(AppointmentRecord).where(AppointmentRecord.appointment_id == appointment_id))


class UserRepository(BaseRepository):
    model = User

    def get_by_username(self, username):
        return self.session.scalar(select(User).where(User.username == username))

    def list_users(self):
        return list(self.session.scalars(select(User).order_by(User.role, User.username)))


class AuditRepository(BaseRepository):
    model = AuditLog

    def record(self, action, user_id=None, username=None, table_name=None, record_id=None, details=None):
        entry = AuditLog(
            action=action,
            user_id=user_id,
            username=username,
            table_name=table_name,
            record_id=record_id,
            details=details,
        )
        self.session.add(entry)
        self.session.flush()
        return entry

    def recent(self, limit=50):
        query = select(AuditLog).order_by(AuditLog.id.desc()).limit(limit)
        return list(self.session.scalars(query))
