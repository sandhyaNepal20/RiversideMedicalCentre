"""Times the main queries on a large synthetic database, first without indexes and then with them."""

import statistics
import time
from datetime import date, timedelta
from pathlib import Path

from sqlalchemy import event, select, text
from sqlalchemy.orm import joinedload

from riverside.data_access import Database
from riverside.data_access.report_queries import DAILY_SCHEDULE, OVERDUE_FOLLOW_UPS, PROFESSIONAL_WORKLOAD
from riverside.database.indexes import PERFORMANCE_INDEXES, add_indexes, drop_indexes
from riverside.database.models import Appointment
from riverside.database.seed import seed_database

EVIDENCE = Path(__file__).resolve().parent.parent / "evidence"
DATABASE_FILE = EVIDENCE / "benchmark.db"
RUNS = 20

PATIENT_HISTORY = """
SELECT a.appointment_date, a.appointment_time, s.service_name, a.status
FROM appointments a
JOIN services s ON s.id = a.service_id
WHERE a.patient_id = :patient
ORDER BY a.appointment_date DESC
"""

CLASH_CHECK = """
SELECT a.appointment_time, s.duration_minutes
FROM appointments a
JOIN services s ON s.id = a.service_id
WHERE a.professional_id = :professional
  AND a.appointment_date = :day
  AND a.status <> 'Cancelled'
"""


def time_query(connection, sql, params):
    """Median time in milliseconds. Very slow queries are only repeated three times."""
    timings = []
    start = time.perf_counter()
    connection.execute(text(sql), params).fetchall()
    first = (time.perf_counter() - start) * 1000
    runs = RUNS if first < 1000 else 3
    for _ in range(runs):
        start = time.perf_counter()
        connection.execute(text(sql), params).fetchall()
        timings.append((time.perf_counter() - start) * 1000)
    return statistics.median(timings)


def query_plan(connection, sql, params):
    rows = connection.execute(text("EXPLAIN QUERY PLAN " + sql), params).fetchall()
    return "\n".join(row[-1] for row in rows)


def measure(engine, queries):
    results = {}
    with engine.connect() as connection:
        for name, sql, params in queries:
            results[name] = (time_query(connection, sql, params), query_plan(connection, sql, params))
    return results


def count_statements(database, day, eager):
    """Count how many SQL statements it takes to show one day's appointments."""
    statements = []

    def remember(connection, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(database.engine, "before_cursor_execute", remember)
    start = time.perf_counter()
    with database.unit_of_work() as uow:
        query = select(Appointment).where(Appointment.appointment_date == day)
        if eager:
            query = query.options(joinedload(Appointment.patient), joinedload(Appointment.professional),
                                  joinedload(Appointment.service))
        for appointment in uow.session.scalars(query):
            _ = (appointment.patient.last_name, appointment.professional.last_name, appointment.service.service_name)
    elapsed = (time.perf_counter() - start) * 1000
    event.remove(database.engine, "before_cursor_execute", remember)
    return len(statements), elapsed


def main():
    EVIDENCE.mkdir(exist_ok=True)
    for path in EVIDENCE.glob("benchmark.db*"):
        path.unlink()

    database = Database(f"sqlite:///{DATABASE_FILE.as_posix()}")
    database.create_tables()
    today = date.today()
    print("Seeding large database...")
    counts = seed_database(database, patient_count=10000, weeks_back=104, weeks_ahead=4, today=today)
    print(counts)

    with database.engine.connect() as connection:
        busy_day = connection.execute(text(
            "SELECT appointment_date FROM appointments GROUP BY appointment_date ORDER BY COUNT(*) DESC LIMIT 1"
        )).scalar()
        patient = connection.execute(text(
            "SELECT patient_id FROM appointments GROUP BY patient_id ORDER BY COUNT(*) DESC LIMIT 1"
        )).scalar()

    month_start = (today - timedelta(days=30)).isoformat()
    queries = [
        ("Daily schedule (4 table join)", DAILY_SCHEDULE, {"day": busy_day}),
        ("Patient history", PATIENT_HISTORY, {"patient": patient}),
        ("Booking clash check", CLASH_CHECK, {"professional": 1, "day": busy_day}),
        ("Workload for last 30 days", PROFESSIONAL_WORKLOAD, {"date_from": month_start, "date_to": today.isoformat()}),
        ("Overdue follow-ups", OVERDUE_FOLLOW_UPS, {"today": today.isoformat()}),
    ]

    drop_indexes(database.engine)
    with database.engine.begin() as connection:
        connection.execute(text("ANALYZE"))
    print("Measuring without indexes...")
    before = measure(database.engine, queries)

    add_indexes(database.engine)
    with database.engine.begin() as connection:
        connection.execute(text("ANALYZE"))
    print("Measuring with indexes...")
    after = measure(database.engine, queries)

    lazy_count, lazy_ms = count_statements(database, busy_day, eager=False)
    eager_count, eager_ms = count_statements(database, busy_day, eager=True)
    database.close()

    lines = [
        "# Performance benchmark",
        "",
        f"Run on {today}. Median of {RUNS} runs per query (3 runs if one run takes over a second). "
        "SQLite file database.",
        "",
        "Data size: " + ", ".join(f"{count} {name}" for name, count in counts.items()),
        "",
        f"Busy day used: {busy_day}. Patient used: {patient}.",
        "",
        "## Query times",
        "",
        "| Query | Without indexes (ms) | With indexes (ms) | Speed-up |",
        "|---|---|---|---|",
    ]
    for name, _, _ in queries:
        slow, fast = before[name][0], after[name][0]
        lines.append(f"| {name} | {slow:.2f} | {fast:.2f} | {slow / fast:.1f}x |")

    lines += ["", "## Query plans", ""]
    for name, _, _ in queries:
        lines += [f"### {name}", "", "Without indexes:", "```", before[name][1], "```",
                  "With indexes:", "```", after[name][1], "```", ""]

    lines += [
        "## Loading related rows (N+1 problem)",
        "",
        "| Loading strategy | SQL statements | Time (ms) |",
        "|---|---|---|",
        f"| Lazy loading (default) | {lazy_count} | {lazy_ms:.1f} |",
        f"| joinedload | {eager_count} | {eager_ms:.1f} |",
        "",
        "Indexes created (riverside/database/indexes.py): " + ", ".join(PERFORMANCE_INDEXES),
    ]
    output = EVIDENCE / "benchmark_results.txt"
    output.write_text("\n".join(lines), encoding="utf-8")
    print("\n".join(lines))
    print(f"\nSaved to {output}")


if __name__ == "__main__":
    main()
