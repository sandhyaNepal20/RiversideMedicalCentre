"""Runs every report query on the demo database and saves the SQL and results as evidence."""

from datetime import date, timedelta
from pathlib import Path

from rich.console import Console
from rich.table import Table

from riverside.config import DATABASE_URL
from riverside.data_access import Database
from riverside.data_access import report_queries as sql

EVIDENCE = Path(__file__).resolve().parent.parent / "evidence"
MAX_ROWS = 10


def main():
    EVIDENCE.mkdir(exist_ok=True)
    today = date.today()
    month_ago = today - timedelta(days=30)
    database = Database(DATABASE_URL)

    with database.unit_of_work() as uow:
        busy_day = uow.reports.busy_days(1)[0]["day"]
        reports = [
            ("Daily schedule (JOIN, ORDER BY)", sql.DAILY_SCHEDULE, uow.reports.daily_schedule(busy_day)),
            ("Missed appointments in last 30 days (WHERE, ORDER BY)", sql.APPOINTMENTS_BY_STATUS,
             uow.reports.appointments_by_status("NoShow", month_ago, today)),
            ("Professional workload (COUNT, SUM, GROUP BY)", sql.PROFESSIONAL_WORKLOAD,
             uow.reports.professional_workload(month_ago, today)),
            ("Service summary (COUNT, AVG, MIN, MAX)", sql.SERVICE_SUMMARY,
             uow.reports.service_summary(today - timedelta(days=90), today)),
            ("Busiest days (GROUP BY, HAVING)", sql.BUSY_DAYS, uow.reports.busy_days(100)),
            ("Patients with 3 or more no-shows (HAVING)", sql.FREQUENT_NO_SHOWS, uow.reports.frequent_no_shows(3)),
            ("No-show rate by service", sql.NO_SHOW_RATE_BY_SERVICE, uow.reports.no_show_rate_by_service()),
            ("Monthly trend (CTE, window SUM and LAG)", sql.MONTHLY_TREND, uow.reports.monthly_trend()),
            ("Top 3 professionals per month (RANK window)", sql.TOP_PROFESSIONALS_BY_MONTH,
             uow.reports.top_professionals_by_month(3)),
            ("Patients not seen in 6 months (NOT EXISTS, correlated subquery)", sql.PATIENTS_NOT_SEEN,
             uow.reports.patients_not_seen_since(today - timedelta(days=180))),
            ("Overdue follow-ups (NOT EXISTS)", sql.OVERDUE_FOLLOW_UPS, uow.reports.overdue_follow_ups(today)),
            ("Utilization (two CTEs, LEFT JOIN)", sql.UTILIZATION, uow.reports.utilization(month_ago, today)),
            ("Patients by age band (CASE, derived table)", sql.AGE_BANDS, uow.reports.age_bands(today)),
        ]
    database.close()

    output_file = EVIDENCE / "report_queries.txt"
    with output_file.open("w", encoding="utf-8") as handle:
        console = Console(file=handle, width=160, force_terminal=False)
        screen = Console()
        for title, query, rows in reports:
            for out in (console, screen):
                out.rule(title)
                out.print(query.strip(), markup=False, highlight=False)
                out.print(f"{len(rows)} row(s) returned, showing up to {MAX_ROWS}")
                if rows:
                    table = Table(show_lines=False)
                    for column in rows[0]:
                        table.add_column(column)
                    for row in rows[:MAX_ROWS]:
                        table.add_row(*[str(value) for value in row.values()])
                    out.print(table)
    print(f"Saved to {output_file}")


if __name__ == "__main__":
    main()
