from sqlalchemy import text

PERFORMANCE_INDEXES = {
    "ix_appointments_patient_date":
        "CREATE INDEX IF NOT EXISTS ix_appointments_patient_date ON appointments (patient_id, appointment_date)",
    "ix_appointments_date_status":
        "CREATE INDEX IF NOT EXISTS ix_appointments_date_status ON appointments (appointment_date, status)",
}


def add_indexes(engine):
    """Only the indexes the benchmark showed a real speed-up for."""
    with engine.begin() as connection:
        for sql in PERFORMANCE_INDEXES.values():
            connection.execute(text(sql))


def drop_indexes(engine):
    with engine.begin() as connection:
        for name in PERFORMANCE_INDEXES:
            connection.execute(text(f"DROP INDEX IF EXISTS {name}"))
