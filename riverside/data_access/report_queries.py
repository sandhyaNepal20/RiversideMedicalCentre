from sqlalchemy import text

DAILY_SCHEDULE = """
SELECT a.id AS appointment_id,
       a.appointment_time AS time,
       p.first_name || ' ' || p.last_name AS patient,
       hp.first_name || ' ' || hp.last_name AS professional,
       s.service_name AS service,
       s.duration_minutes AS minutes,
       a.status
FROM appointments a
JOIN patients p ON p.id = a.patient_id
JOIN healthcare_professionals hp ON hp.id = a.professional_id
JOIN services s ON s.id = a.service_id
WHERE a.appointment_date = :day
ORDER BY a.appointment_time, professional
"""

APPOINTMENTS_BY_STATUS = """
SELECT a.id AS appointment_id,
       a.appointment_date AS date,
       a.appointment_time AS time,
       p.first_name || ' ' || p.last_name AS patient,
       hp.first_name || ' ' || hp.last_name AS professional,
       s.service_name AS service
FROM appointments a
JOIN patients p ON p.id = a.patient_id
JOIN healthcare_professionals hp ON hp.id = a.professional_id
JOIN services s ON s.id = a.service_id
WHERE a.status = :status
  AND a.appointment_date BETWEEN :date_from AND :date_to
ORDER BY a.appointment_date DESC, a.appointment_time DESC
LIMIT :limit
"""

PROFESSIONAL_WORKLOAD = """
SELECT hp.first_name || ' ' || hp.last_name AS professional,
       hp.role,
       COUNT(a.id) AS appointments,
       COALESCE(SUM(s.duration_minutes), 0) AS booked_minutes,
       COUNT(DISTINCT a.patient_id) AS different_patients
FROM healthcare_professionals hp
LEFT JOIN appointments a
       ON a.professional_id = hp.id
      AND a.status <> 'Cancelled'
      AND a.appointment_date BETWEEN :date_from AND :date_to
LEFT JOIN services s ON s.id = a.service_id
WHERE hp.is_active = 1
GROUP BY hp.id
ORDER BY appointments DESC
"""

SERVICE_SUMMARY = """
SELECT s.service_name AS service,
       s.duration_minutes AS minutes,
       COUNT(a.id) AS appointments,
       COALESCE(SUM(a.status = 'Completed'), 0) AS completed,
       ROUND(AVG((julianday(a.appointment_date) - julianday(p.date_of_birth)) / 365.25), 1) AS average_age,
       MIN(a.appointment_date) AS first_appointment,
       MAX(a.appointment_date) AS last_appointment
FROM services s
LEFT JOIN appointments a
       ON a.service_id = s.id
      AND a.appointment_date BETWEEN :date_from AND :date_to
LEFT JOIN patients p ON p.id = a.patient_id
GROUP BY s.id
ORDER BY appointments DESC
"""

BUSY_DAYS = """
SELECT appointment_date AS day,
       COUNT(*) AS appointments,
       COUNT(DISTINCT professional_id) AS professionals_working
FROM appointments
WHERE status <> 'Cancelled'
GROUP BY appointment_date
HAVING COUNT(*) >= :minimum
ORDER BY appointments DESC, day
LIMIT 20
"""

FREQUENT_NO_SHOWS = """
SELECT p.id AS patient_id,
       p.first_name || ' ' || p.last_name AS patient,
       p.phone,
       COUNT(*) AS no_shows,
       MAX(a.appointment_date) AS latest_no_show
FROM appointments a
JOIN patients p ON p.id = a.patient_id
WHERE a.status = 'NoShow'
GROUP BY p.id
HAVING COUNT(*) >= :minimum
ORDER BY no_shows DESC, latest_no_show DESC
"""

NO_SHOW_RATE_BY_SERVICE = """
SELECT s.service_name AS service,
       COUNT(*) AS past_appointments,
       SUM(a.status = 'NoShow') AS no_shows,
       ROUND(100.0 * SUM(a.status = 'NoShow') / COUNT(*), 1) AS no_show_percent
FROM appointments a
JOIN services s ON s.id = a.service_id
WHERE a.status IN ('Completed', 'NoShow')
GROUP BY s.id
ORDER BY no_show_percent DESC
"""

MONTHLY_TREND = """
WITH monthly AS (
    SELECT strftime('%Y-%m', appointment_date) AS month,
           COUNT(*) AS total,
           SUM(status = 'Completed') AS completed,
           SUM(status = 'NoShow') AS no_shows,
           SUM(status = 'Cancelled') AS cancelled
    FROM appointments
    GROUP BY month
)
SELECT month,
       total,
       completed,
       no_shows,
       cancelled,
       SUM(total) OVER (ORDER BY month) AS running_total,
       total - LAG(total) OVER (ORDER BY month) AS change_from_last_month
FROM monthly
ORDER BY month
"""

TOP_PROFESSIONALS_BY_MONTH = """
WITH monthly_completed AS (
    SELECT strftime('%Y-%m', appointment_date) AS month,
           professional_id,
           COUNT(*) AS completed
    FROM appointments
    WHERE status = 'Completed'
    GROUP BY month, professional_id
),
ranked AS (
    SELECT mc.month,
           hp.first_name || ' ' || hp.last_name AS professional,
           mc.completed,
           RANK() OVER (PARTITION BY mc.month ORDER BY mc.completed DESC) AS position
    FROM monthly_completed mc
    JOIN healthcare_professionals hp ON hp.id = mc.professional_id
)
SELECT month, position, professional, completed
FROM ranked
WHERE position <= :top
ORDER BY month DESC, position
"""

PATIENTS_NOT_SEEN = """
SELECT p.id AS patient_id,
       p.first_name || ' ' || p.last_name AS patient,
       p.registration_date,
       (SELECT MAX(a.appointment_date) FROM appointments a WHERE a.patient_id = p.id) AS last_appointment
FROM patients p
WHERE p.is_active = 1
  AND NOT EXISTS (
        SELECT 1
        FROM appointments a
        WHERE a.patient_id = p.id
          AND a.status <> 'Cancelled'
          AND a.appointment_date >= :since
  )
ORDER BY last_appointment
LIMIT 50
"""

OVERDUE_FOLLOW_UPS = """
SELECT r.id AS record_id,
       p.first_name || ' ' || p.last_name AS patient,
       p.phone,
       a.appointment_date AS seen_on,
       hp.first_name || ' ' || hp.last_name AS professional,
       r.follow_up_date,
       CAST(julianday(:today) - julianday(r.follow_up_date) AS INTEGER) AS days_overdue
FROM appointment_records r
JOIN appointments a ON a.id = r.appointment_id
JOIN patients p ON p.id = a.patient_id
JOIN healthcare_professionals hp ON hp.id = a.professional_id
WHERE r.follow_up_required = 1
  AND r.follow_up_date < :today
  AND NOT EXISTS (
        SELECT 1
        FROM appointments later
        WHERE later.patient_id = a.patient_id
          AND later.appointment_date > a.appointment_date
          AND later.status <> 'Cancelled'
  )
ORDER BY days_overdue DESC
LIMIT 50
"""

UTILIZATION = """
WITH available AS (
    SELECT professional_id,
           SUM((strftime('%s', end_time) - strftime('%s', start_time)) / 60) AS available_minutes
    FROM professional_availability
    WHERE available_date BETWEEN :date_from AND :date_to
    GROUP BY professional_id
),
booked AS (
    SELECT a.professional_id,
           SUM(s.duration_minutes) AS booked_minutes
    FROM appointments a
    JOIN services s ON s.id = a.service_id
    WHERE a.appointment_date BETWEEN :date_from AND :date_to
      AND a.status <> 'Cancelled'
    GROUP BY a.professional_id
)
SELECT hp.first_name || ' ' || hp.last_name AS professional,
       hp.role,
       av.available_minutes,
       COALESCE(b.booked_minutes, 0) AS booked_minutes,
       ROUND(100.0 * COALESCE(b.booked_minutes, 0) / av.available_minutes, 1) AS percent_used
FROM available av
JOIN healthcare_professionals hp ON hp.id = av.professional_id
LEFT JOIN booked b ON b.professional_id = av.professional_id
ORDER BY percent_used DESC
"""

AGE_BANDS = """
SELECT CASE
           WHEN age < 18 THEN '0-17'
           WHEN age < 40 THEN '18-39'
           WHEN age < 65 THEN '40-64'
           ELSE '65+'
       END AS age_band,
       COUNT(*) AS patients
FROM (
    SELECT CAST((julianday(:today) - julianday(date_of_birth)) / 365.25 AS INTEGER) AS age
    FROM patients
    WHERE is_active = 1
)
GROUP BY age_band
ORDER BY MIN(age)
"""


def as_text(value):
    """Raw SQL compares dates as ISO text, so convert date objects first."""
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return value


class ReportQueries:
    """Hand written SQL used for summaries. Every value is passed as a bound parameter."""

    def __init__(self, session):
        self.session = session

    def run(self, sql, **params):
        clean_params = {name: as_text(value) for name, value in params.items()}
        result = self.session.execute(text(sql), clean_params)
        return [dict(row) for row in result.mappings()]

    def daily_schedule(self, day):
        return self.run(DAILY_SCHEDULE, day=day)

    def appointments_by_status(self, status, date_from, date_to, limit=100):
        return self.run(APPOINTMENTS_BY_STATUS, status=status, date_from=date_from, date_to=date_to, limit=limit)

    def professional_workload(self, date_from, date_to):
        return self.run(PROFESSIONAL_WORKLOAD, date_from=date_from, date_to=date_to)

    def service_summary(self, date_from, date_to):
        return self.run(SERVICE_SUMMARY, date_from=date_from, date_to=date_to)

    def busy_days(self, minimum):
        return self.run(BUSY_DAYS, minimum=minimum)

    def frequent_no_shows(self, minimum):
        return self.run(FREQUENT_NO_SHOWS, minimum=minimum)

    def no_show_rate_by_service(self):
        return self.run(NO_SHOW_RATE_BY_SERVICE)

    def monthly_trend(self):
        return self.run(MONTHLY_TREND)

    def top_professionals_by_month(self, top=3):
        return self.run(TOP_PROFESSIONALS_BY_MONTH, top=top)

    def patients_not_seen_since(self, since):
        return self.run(PATIENTS_NOT_SEEN, since=since)

    def overdue_follow_ups(self, today):
        return self.run(OVERDUE_FOLLOW_UPS, today=today)

    def utilization(self, date_from, date_to):
        return self.run(UTILIZATION, date_from=date_from, date_to=date_to)

    def age_bands(self, today):
        return self.run(AGE_BANDS, today=today)
