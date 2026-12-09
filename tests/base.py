import tempfile
import unittest
from datetime import date, time
from pathlib import Path

from riverside.business.appointment_service import AppointmentService
from riverside.business.auth_service import AuthService
from riverside.business.patient_service import PatientService
from riverside.business.permissions import CurrentUser
from riverside.business.record_service import RecordService
from riverside.business.report_service import ReportService
from riverside.business.staff_service import StaffService
from riverside.data_access import Database
from riverside.database.models import (
    HealthcareProfessional,
    Patient,
    ProfessionalAvailability,
    Service,
    User,
)
from riverside.passwords import hash_password

TODAY = date(2030, 1, 7)
WORK_DAY = date(2030, 1, 14)
PASSWORD = "Password123"
PASSWORD_HASH = hash_password(PASSWORD)


def fixed_today():
    return TODAY


class DatabaseTestCase(unittest.TestCase):
    """Gives every test its own empty SQLite database file."""

    def setUp(self):
        self.temp_folder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        database_file = Path(self.temp_folder.name) / "test.db"
        self.database = Database(f"sqlite:///{database_file.as_posix()}")
        self.database.create_tables()

    def tearDown(self):
        self.database.close()
        self.temp_folder.cleanup()


class PracticeTestCase(DatabaseTestCase):
    """A small practice: three services, two professionals, two patients and one user of each role."""

    def setUp(self):
        super().setUp()
        self.add_sample_data()
        self.auth = AuthService(self.database)
        self.patients = PatientService(self.database, today=fixed_today)
        self.staff = StaffService(self.database, today=fixed_today)
        self.appointments = AppointmentService(self.database, today=fixed_today)
        self.records = RecordService(self.database, today=fixed_today)
        self.reports = ReportService(self.database, today=fixed_today)

    def add_sample_data(self):
        with self.database.unit_of_work() as uow:
            consultation = Service(service_name="General Consultation", duration_minutes=15)
            review = Service(service_name="Chronic Disease Review", duration_minutes=30)
            vaccination = Service(service_name="Vaccination", duration_minutes=15)
            gp = HealthcareProfessional(first_name="Sarah", last_name="Okafor", role="GP")
            gp.services = [consultation, review]
            nurse = HealthcareProfessional(first_name="Tom", last_name="Hughes", role="Nurse")
            nurse.services = [vaccination, review]
            uow.session.add_all([consultation, review, vaccination, gp, nurse])
            uow.session.flush()

            for professional in (gp, nurse):
                for day in (TODAY, WORK_DAY):
                    uow.session.add(ProfessionalAvailability(professional_id=professional.id, available_date=day,
                                                             start_time=time(9, 0), end_time=time(12, 0)))

            alice = Patient(nhs_number="9990000018", first_name="Alice", last_name="Brown",
                            date_of_birth=date(1980, 5, 1), registration_date=date(2020, 1, 1), postcode="TW1 4SX")
            bob = Patient(nhs_number="9990000026", first_name="Bob", last_name="Green",
                          date_of_birth=date(1975, 2, 3), registration_date=date(2020, 1, 1))
            uow.session.add_all([alice, bob])

            admin = User(username="admin", password_hash=PASSWORD_HASH, role="admin")
            reception = User(username="reception", password_hash=PASSWORD_HASH, role="receptionist")
            doctor = User(username="sokafor", password_hash=PASSWORD_HASH, role="clinician", professional_id=gp.id)
            nurse_user = User(username="thughes", password_hash=PASSWORD_HASH, role="clinician",
                              professional_id=nurse.id)
            uow.session.add_all([admin, reception, doctor, nurse_user])
            uow.session.flush()

            self.ids = {
                "consultation": consultation.id,
                "review": review.id,
                "vaccination": vaccination.id,
                "gp": gp.id,
                "nurse": nurse.id,
                "alice": alice.id,
                "bob": bob.id,
            }
            self.admin = CurrentUser(admin.id, "admin", "admin")
            self.reception = CurrentUser(reception.id, "reception", "receptionist")
            self.doctor = CurrentUser(doctor.id, "sokafor", "clinician", gp.id)
            self.nurse = CurrentUser(nurse_user.id, "thughes", "clinician", nurse.id)

    def book(self, start_time, patient="alice", professional="gp", service="consultation", day=WORK_DAY):
        return self.appointments.book(self.reception, self.ids[patient], self.ids[professional],
                                      self.ids[service], day, start_time)
