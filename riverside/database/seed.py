import random
from datetime import date, datetime, time, timedelta

from faker import Faker
from sqlalchemy import insert

from riverside.database.models import (
    Appointment,
    AppointmentRecord,
    HealthcareProfessional,
    Patient,
    ProfessionalAvailability,
    Service,
    Specialism,
    User,
)
from riverside.nhs_numbers import make_test_nhs_number
from riverside.passwords import hash_password

DEMO_PASSWORDS = {
    "admin": "Admin#2026",
    "receptionist": "Reception#2026",
    "clinician": "Clinic#2026",
}

SERVICES = [
    ("General Consultation", "Standard GP appointment", 15),
    ("Extended Consultation", "Longer GP appointment for complex problems", 30),
    ("Telephone Consultation", "Call back from a clinician", 15),
    ("Chronic Disease Review", "Annual review for diabetes, asthma or COPD", 30),
    ("Vaccination", "Routine and travel vaccines", 15),
    ("Blood Test", "Phlebotomy appointment", 15),
    ("Wound Care", "Dressing change and wound check", 30),
    ("Cervical Screening", "Routine smear test", 15),
    ("Health Check", "NHS health check for adults aged 40 to 74", 30),
    ("Physiotherapy Assessment", "First contact physiotherapy", 45),
    ("Medication Review", "Review of repeat prescriptions", 30),
]

SERVICES_BY_ROLE = {
    "GP": ["General Consultation", "Extended Consultation", "Telephone Consultation", "Chronic Disease Review"],
    "Nurse": ["Chronic Disease Review", "Vaccination", "Wound Care", "Cervical Screening", "Health Check", "Blood Test"],
    "Healthcare Assistant": ["Blood Test", "Vaccination", "Health Check"],
    "Physiotherapist": ["Physiotherapy Assessment"],
    "Pharmacist": ["Medication Review", "Telephone Consultation"],
}

SPECIALISMS_BY_ROLE = {
    "GP": ["Family Medicine", "Mental Health", "Child Health", "Elderly Care", "Minor Surgery", "Diabetes"],
    "Nurse": ["Diabetes", "Asthma and COPD", "Travel Health", "Sexual Health"],
    "Healthcare Assistant": ["Phlebotomy"],
    "Physiotherapist": ["Musculoskeletal"],
    "Pharmacist": ["Prescribing"],
}

STAFF_ROLES = ["GP"] * 5 + ["Nurse"] * 3 + ["Healthcare Assistant"] * 2 + ["Physiotherapist", "Pharmacist"]

TOWNS = ["Twickenham", "Richmond", "Teddington", "Hampton", "Whitton", "Isleworth", "Strawberry Hill"]

OUTCOMES = [
    ("Advice given", "Patient advised on self care. No further action."),
    ("Prescription issued", "Prescription issued. Review if symptoms continue."),
    ("Referred to hospital", "Routine referral sent to secondary care."),
    ("Test results normal", "Results discussed with patient. Within normal range."),
    ("Treatment completed", "Procedure completed without complications."),
    ("Further tests needed", "Blood tests requested. Book review once results are back."),
]

MORNING = (time(9, 0), time(12, 30))
AFTERNOON = (time(13, 30), time(17, 0))


def add_minutes(clock_time, minutes):
    return (datetime.combine(date.min, clock_time) + timedelta(minutes=minutes)).time()


def make_patients(fake, count, today):
    patients = []
    sequence = 1
    while len(patients) < count:
        nhs_number = make_test_nhs_number(sequence)
        sequence += 1
        if nhs_number is None:
            continue
        first_name = fake.first_name()
        last_name = fake.last_name()
        date_of_birth = fake.date_between(start_date=today - timedelta(days=95 * 365), end_date=today)
        earliest = max(date_of_birth, date(2005, 1, 1))
        patients.append(
            {
                "nhs_number": nhs_number,
                "first_name": first_name,
                "last_name": last_name,
                "date_of_birth": date_of_birth,
                "address_line": fake.street_address().replace("\n", ", "),
                "city": random.choice(TOWNS),
                "postcode": fake.postcode(),
                "phone": f"07700 900{random.randint(0, 999):03d}",
                "email": f"{first_name}.{last_name}{len(patients) + 1}@example.com".lower().replace("'", ""),
                "registration_date": fake.date_between(start_date=earliest, end_date=today),
                "is_active": random.random() > 0.03,
            }
        )
    return patients


def pick_status(day, today):
    roll = random.random()
    if day < today:
        if roll < 0.10:
            return "Cancelled"
        if roll < 0.18:
            return "NoShow"
        return "Completed"
    return "Cancelled" if roll < 0.08 else "Scheduled"


def seed_database(database, patient_count=2000, weeks_back=12, weeks_ahead=4, seed=7003, today=None):
    """Fill an empty database with synthetic data. Returns a count of rows created."""
    today = today or date.today()
    random.seed(seed)
    fake = Faker("en_GB")
    fake.seed_instance(seed)
    counts = {}

    with database.unit_of_work() as uow:
        session = uow.session

        services = {name: Service(service_name=name, description=text, duration_minutes=minutes)
                    for name, text, minutes in SERVICES}
        session.add_all(services.values())

        specialisms = {}
        for names in SPECIALISMS_BY_ROLE.values():
            for name in names:
                specialisms.setdefault(name, Specialism(name=name))
        session.add_all(specialisms.values())

        professionals = []
        for role in STAFF_ROLES:
            professional = HealthcareProfessional(first_name=fake.first_name(), last_name=fake.last_name(), role=role)
            professional.services = [services[name] for name in SERVICES_BY_ROLE[role]]
            chosen = random.sample(SPECIALISMS_BY_ROLE[role], k=min(2, len(SPECIALISMS_BY_ROLE[role])))
            professional.specialisms = [specialisms[name] for name in chosen]
            professionals.append(professional)
        session.add_all(professionals)
        session.flush()

        clinician_hash = hash_password(DEMO_PASSWORDS["clinician"])
        users = [
            User(username="admin", password_hash=hash_password(DEMO_PASSWORDS["admin"]), role="admin"),
            User(username="reception1", password_hash=hash_password(DEMO_PASSWORDS["receptionist"]), role="receptionist"),
            User(username="reception2", password_hash=hash_password(DEMO_PASSWORDS["receptionist"]), role="receptionist"),
        ]
        clinician_users = {}
        for professional in professionals:
            username = f"{professional.first_name[0]}{professional.last_name}".lower().replace("'", "").replace(" ", "")
            if any(user.username == username for user in users):
                username = f"{username}{professional.id}"
            user = User(username=username, password_hash=clinician_hash, role="clinician",
                        professional_id=professional.id)
            users.append(user)
            clinician_users[professional.id] = user
        session.add_all(users)
        session.flush()
        receptionist_ids = [user.id for user in users if user.role in ("admin", "receptionist")]

        patient_rows = make_patients(fake, patient_count, today)
        session.execute(insert(Patient), patient_rows)
        patient_ids = list(range(1, patient_count + 1))

        first_day = today - timedelta(weeks=weeks_back)
        last_day = today + timedelta(weeks=weeks_ahead)
        working_days = {p.id: random.sample(range(5), k=random.choice([4, 5])) for p in professionals}

        availability_rows = []
        appointment_rows = []
        patient_days = set()
        day = first_day
        while day <= last_day:
            if day.weekday() < 5:
                fill_rate = 0.75 if day <= today else max(0.2, 0.7 - (day - today).days * 0.02)
                for professional in professionals:
                    if day.weekday() not in working_days[professional.id]:
                        continue
                    for block_start, block_end in (MORNING, AFTERNOON):
                        availability_rows.append({"professional_id": professional.id, "available_date": day,
                                                  "start_time": block_start, "end_time": block_end})
                        slot = block_start
                        while True:
                            service = random.choice(professional.services)
                            slot_end = add_minutes(slot, service.duration_minutes)
                            if slot_end > block_end:
                                break
                            patient_id = random.choice(patient_ids)
                            if random.random() < fill_rate and (patient_id, day) not in patient_days:
                                patient_days.add((patient_id, day))
                                appointment_rows.append({
                                    "patient_id": patient_id,
                                    "professional_id": professional.id,
                                    "service_id": service.id,
                                    "booked_by_user_id": random.choice(receptionist_ids),
                                    "appointment_date": day,
                                    "appointment_time": slot,
                                    "status": pick_status(day, today),
                                    "created_at": datetime.combine(day - timedelta(days=random.randint(1, 21)),
                                                                   time(8, 0)),
                                })
                                slot = slot_end
                            else:
                                slot = add_minutes(slot, 15)
            day += timedelta(days=1)

        session.execute(insert(ProfessionalAvailability), availability_rows)
        session.execute(insert(Appointment), appointment_rows)

        record_rows = []
        for appointment_id, row in enumerate(appointment_rows, start=1):
            if row["status"] != "Completed":
                continue
            outcome, notes = random.choice(OUTCOMES)
            needs_follow_up = random.random() < 0.15
            record_rows.append({
                "appointment_id": appointment_id,
                "outcome": outcome,
                "notes": notes,
                "follow_up_required": needs_follow_up,
                "follow_up_date": row["appointment_date"] + timedelta(days=random.randint(14, 56))
                if needs_follow_up else None,
                "recorded_by_user_id": clinician_users[row["professional_id"]].id,
                "recorded_at": datetime.combine(row["appointment_date"], time(18, 0)),
            })
        if record_rows:
            session.execute(insert(AppointmentRecord), record_rows)

        counts = {
            "services": len(services),
            "specialisms": len(specialisms),
            "professionals": len(professionals),
            "users": len(users),
            "patients": len(patient_rows),
            "availability": len(availability_rows),
            "appointments": len(appointment_rows),
            "records": len(record_rows),
        }
    return counts
