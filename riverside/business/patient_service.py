from datetime import date, datetime

from riverside.business import validation
from riverside.business.permissions import requires
from riverside.database.models import Patient
from riverside.errors import NotFoundError, ValidationError

CONTACT_FIELDS = ("address_line", "city", "postcode", "phone", "email")


class PatientService:
    def __init__(self, database, today=date.today):
        self.database = database
        self.today = today

    @requires("patients.view")
    def search(self, user, term, include_inactive=False):
        if len((term or "").strip()) < 2:
            raise ValidationError("Type at least 2 characters to search.")
        with self.database.unit_of_work() as uow:
            return uow.patients.search(term, include_inactive)

    @requires("patients.view")
    def count(self, user, include_inactive=False):
        with self.database.unit_of_work() as uow:
            return uow.patients.count(include_inactive)

    @requires("patients.view")
    def get(self, user, patient_id):
        with self.database.unit_of_work() as uow:
            patient = uow.patients.get(patient_id)
            if patient is None:
                raise NotFoundError(f"Patient {patient_id} not found.")
            return patient

    @requires("patients.view")
    def history(self, user, patient_id):
        """Appointment history as plain rows. Clinical notes are left out unless the user may see them."""
        show_notes = user.can("records.view")
        rows = []
        with self.database.unit_of_work() as uow:
            if uow.patients.get(patient_id) is None:
                raise NotFoundError(f"Patient {patient_id} not found.")
            for appointment in uow.patients.appointment_history(patient_id):
                record = appointment.record
                rows.append(
                    {
                        "id": appointment.id,
                        "date": appointment.appointment_date,
                        "time": appointment.appointment_time.strftime("%H:%M"),
                        "service": appointment.service.service_name,
                        "professional": appointment.professional.full_name,
                        "status": appointment.status,
                        "outcome": record.outcome if record else "",
                        "notes": (record.notes or "") if record and show_notes else "",
                    }
                )
            if show_notes:
                uow.audit.record("view_history", user.id, user.username, "patients", patient_id)
        return rows

    @requires("patients.edit")
    def register(self, user, nhs_number, first_name, last_name, date_of_birth, address_line=None, city=None,
                 postcode=None, phone=None, email=None):
        today = self.today()
        details = {
            "nhs_number": validation.clean_nhs_number(nhs_number),
            "first_name": validation.clean_name(first_name, "First name"),
            "last_name": validation.clean_name(last_name, "Last name"),
            "date_of_birth": validation.parse_date(date_of_birth, "Date of birth"),
            "address_line": validation.clean_text(address_line, "Address"),
            "city": validation.clean_text(city, "City", 100),
            "postcode": validation.clean_postcode(postcode),
            "phone": validation.clean_phone(phone),
            "email": validation.clean_email(email),
            "registration_date": today,
        }
        validation.check_date_of_birth(details["date_of_birth"], today)

        with self.database.unit_of_work() as uow:
            if uow.patients.get_by_nhs_number(details["nhs_number"]):
                raise ValidationError("A patient with this NHS number is already registered.")
            same_person = uow.patients.find_same_person(
                details["first_name"], details["last_name"], details["date_of_birth"]
            )
            if same_person:
                raise ValidationError(
                    f"Possible duplicate: patient {same_person.id} has the same name and date of birth."
                )
            patient = uow.patients.add(Patient(**details))
            uow.audit.record("create", user.id, user.username, "patients", patient.id)
            return patient

    @requires("patients.edit")
    def update_contact(self, user, patient_id, **changes):
        unknown = set(changes) - set(CONTACT_FIELDS)
        if unknown:
            raise ValidationError(f"These fields cannot be changed here: {', '.join(sorted(unknown))}.")

        cleaners = {
            "address_line": lambda value: validation.clean_text(value, "Address"),
            "city": lambda value: validation.clean_text(value, "City", 100),
            "postcode": validation.clean_postcode,
            "phone": validation.clean_phone,
            "email": validation.clean_email,
        }
        cleaned = {field: cleaners[field](value) for field, value in changes.items()}

        with self.database.unit_of_work() as uow:
            patient = uow.patients.get(patient_id)
            if patient is None:
                raise NotFoundError(f"Patient {patient_id} not found.")
            uow.patients.update(patient, **cleaned)
            uow.audit.record("update", user.id, user.username, "patients", patient.id, ",".join(cleaned))
            return patient

    @requires("patients.edit")
    def deactivate(self, user, patient_id):
        """Mark a patient as no longer registered and cancel their future appointments."""
        with self.database.unit_of_work() as uow:
            patient = uow.patients.get(patient_id)
            if patient is None:
                raise NotFoundError(f"Patient {patient_id} not found.")
            cancelled = 0
            for appointment in uow.appointments.future_scheduled_for_patient(patient_id, self.today()):
                uow.appointments.update(appointment, status="Cancelled", updated_at=datetime.now())
                cancelled += 1
            uow.patients.update(patient, is_active=False)
            uow.audit.record("deactivate", user.id, user.username, "patients", patient.id, f"cancelled={cancelled}")
            return cancelled

    @requires("patients.edit")
    def reactivate(self, user, patient_id):
        with self.database.unit_of_work() as uow:
            patient = uow.patients.get(patient_id)
            if patient is None:
                raise NotFoundError(f"Patient {patient_id} not found.")
            uow.patients.update(patient, is_active=True)
            uow.audit.record("reactivate", user.id, user.username, "patients", patient.id)

    @requires("patients.delete")
    def delete(self, user, patient_id):
        """Only patients registered by mistake (no appointments) can be deleted."""
        with self.database.unit_of_work() as uow:
            patient = uow.patients.get(patient_id)
            if patient is None:
                raise NotFoundError(f"Patient {patient_id} not found.")
            if uow.patients.has_appointments(patient_id):
                raise ValidationError("This patient has appointment history. Deactivate them instead of deleting.")
            uow.patients.delete(patient)
            uow.audit.record("delete", user.id, user.username, "patients", patient_id)
