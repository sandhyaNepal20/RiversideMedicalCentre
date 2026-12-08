"""Walks through create, read, update and delete using the business layer and logs the SQL each step sends."""

import logging
from datetime import date, timedelta
from pathlib import Path

from riverside.business.appointment_service import AppointmentService
from riverside.business.auth_service import AuthService
from riverside.business.patient_service import PatientService
from riverside.business.staff_service import StaffService
from riverside.data_access import Database
from riverside.database.seed import DEMO_PASSWORDS, seed_database
from riverside.errors import RiversideError

EVIDENCE = Path(__file__).resolve().parent.parent / "evidence"
DATABASE_FILE = EVIDENCE / "crud_demo.db"
LOG_FILE = EVIDENCE / "crud_demo_sql.txt"


def step(title):
    logging.getLogger("demo").info("")
    logging.getLogger("demo").info("========== %s ==========", title)


def next_working_day(database, professional_id):
    day = date.today() + timedelta(days=1)
    for _ in range(14):
        with database.unit_of_work() as uow:
            if uow.professionals.availability_on(professional_id, day):
                return day
        day += timedelta(days=1)
    raise RuntimeError("No availability found")


def main():
    EVIDENCE.mkdir(exist_ok=True)
    for path in EVIDENCE.glob("crud_demo.db*"):
        path.unlink()

    database = Database(f"sqlite:///{DATABASE_FILE.as_posix()}")
    database.create_tables()
    seed_database(database, patient_count=200, weeks_back=2, weeks_ahead=2)

    logging.basicConfig(filename=LOG_FILE, filemode="w", level=logging.INFO, format="%(name)s | %(message)s")
    logging.getLogger("sqlalchemy.engine").setLevel(logging.INFO)

    auth = AuthService(database)
    patients = PatientService(database)
    appointments = AppointmentService(database)
    staff = StaffService(database)
    demo = logging.getLogger("demo")

    step("Login as receptionist")
    reception = auth.login("reception1", DEMO_PASSWORDS["receptionist"])

    step("CREATE: register a patient")
    patient = patients.register(reception, nhs_number="9990999996", first_name="Demo", last_name="Patient",
                                date_of_birth="1990-06-15", postcode="tw1 4sx", phone="07700 900001",
                                email="demo.patient@example.com")
    demo.info("Created patient id %s", patient.id)

    step("READ: search for the patient")
    found = patients.search(reception, "Demo")
    demo.info("Found %s", [p.full_name for p in found])

    step("UPDATE: change phone number")
    patients.update_contact(reception, patient.id, phone="07700 900002")

    services = staff.list_services(reception)
    consultation = next(s for s in services if s.service_name == "General Consultation")
    gp = staff.professionals_for_service(reception, consultation.id)[0]
    day = next_working_day(database, gp.id)
    free_time = "17:30"

    step("CREATE: admin adds an evening clinic for the GP")
    admin = auth.login("admin", DEMO_PASSWORDS["admin"])
    staff.add_availability(admin, gp.id, day, "17:30", "18:30")

    step("CREATE: book an appointment")
    appointment = appointments.book(reception, patient.id, gp.id, consultation.id, day, free_time)
    demo.info("Booked appointment %s on %s at %s", appointment.id, day, free_time)

    step("INVALID: try to book the same slot for another patient")
    try:
        appointments.book(reception, 1, gp.id, consultation.id, day, free_time)
    except RiversideError as problem:
        demo.info("Rejected: %s", problem)

    step("UPDATE: cancel the appointment")
    appointments.cancel(reception, appointment.id)

    step("DELETE: try to delete patient with history (should be refused)")
    try:
        patients.delete(admin, patient.id)
    except RiversideError as problem:
        demo.info("Rejected: %s", problem)

    step("DELETE: register and delete a patient added by mistake")
    mistake = patients.register(reception, nhs_number="9990999988", first_name="Wrong", last_name="Entry",
                                date_of_birth="1985-01-01")
    patients.delete(admin, mistake.id)
    demo.info("Deleted patient %s", mistake.id)

    database.close()
    print(f"SQL log saved to {LOG_FILE}")


if __name__ == "__main__":
    main()
