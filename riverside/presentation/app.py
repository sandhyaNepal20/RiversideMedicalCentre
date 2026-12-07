from riverside.business.appointment_service import AppointmentService
from riverside.business.auth_service import AuthService
from riverside.business.patient_service import PatientService
from riverside.business.record_service import RecordService
from riverside.business.report_service import ReportService
from riverside.business.staff_service import StaffService
from riverside.errors import RiversideError
from riverside.presentation.admin_menu import AdminMenu
from riverside.presentation.appointment_menu import AppointmentMenu
from riverside.presentation.clinical_menu import ClinicalMenu
from riverside.presentation.console import (
    ask,
    ask_password,
    console,
    error,
    heading,
    info,
    run_menu,
    success,
)
from riverside.presentation.patient_menu import PatientMenu
from riverside.presentation.report_menu import ReportMenu
from riverside.presentation.staff_menu import StaffMenu


class RiversideApp:
    """Console front end. Talks only to the business layer, never to the database."""

    def __init__(self, database):
        self.auth = AuthService(database)
        self.patients = PatientService(database)
        self.staff = StaffService(database)
        self.appointments = AppointmentService(database)
        self.records = RecordService(database)
        self.reports = ReportService(database)
        self.user = None

    def run(self):
        heading("Riverside Medical Centre")
        info("Synthetic data only. Do not enter real patient information.")
        while True:
            if not self.login():
                return
            self.main_menu()
            info(f"Logged out {self.user.username}.")
            self.user = None

    def login(self):
        while True:
            username = ask("Username (blank to quit)")
            if not username:
                return False
            password = ask_password()
            try:
                self.user = self.auth.login(username, password)
                success(f"Welcome {self.user.username} ({self.user.role}).")
                return True
            except RiversideError as problem:
                error(str(problem))

    def main_menu(self):
        options = []
        if self.user.can("patients.view"):
            options.append(("Patients", PatientMenu(self).show))
        if self.user.can("appointments.view"):
            options.append(("Appointments", AppointmentMenu(self).show))
        if self.user.can("records.write"):
            options.append(("My clinic", ClinicalMenu(self).show))
        if self.user.can("reports.view"):
            options.append(("Reports", ReportMenu(self).show))
        if self.user.can("staff.manage"):
            options.append(("Staff and services", StaffMenu(self).show))
        if self.user.can("users.manage"):
            options.append(("User accounts and audit", AdminMenu(self).show))
        options.append(("Change my password", self.change_password))
        run_menu(f"Main menu - {self.user.username}", options)

    def change_password(self):
        old_password = ask_password("Current password")
        new_password = ask_password("New password")
        self.auth.change_password(self.user, old_password, new_password)
        console.print("[green]Password changed.")
