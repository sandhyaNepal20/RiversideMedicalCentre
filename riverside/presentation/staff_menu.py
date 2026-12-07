from riverside.database.models import PROFESSIONAL_ROLES
from riverside.presentation.console import (
    ask,
    ask_date,
    ask_number,
    choose,
    confirm,
    run_menu,
    show_table,
    success,
)


class StaffMenu:
    def __init__(self, app):
        self.app = app

    def show(self):
        run_menu(
            "Staff and services",
            [
                ("List professionals", self.list_professionals),
                ("Add professional", self.add_professional),
                ("Activate or deactivate professional", self.toggle_professional),
                ("Add availability", self.add_availability),
                ("Give a professional a service", self.add_service_to_professional),
                ("List services", self.list_services),
                ("Add service", self.add_service),
                ("Activate or deactivate service", self.toggle_service),
            ],
        )

    def list_professionals(self):
        professionals = self.app.staff.list_professionals(self.app.user, active_only=False)
        rows = [
            {
                "id": p.id,
                "name": p.full_name,
                "role": p.role,
                "specialisms": ", ".join(s.name for s in p.specialisms),
                "services": ", ".join(s.service_name for s in p.services),
                "active": "yes" if p.is_active else "no",
            }
            for p in professionals
        ]
        show_table("Healthcare professionals", rows)

    def add_professional(self):
        first_name = ask("First name", required=True)
        last_name = ask("Last name", required=True)
        role = choose("Role", [(role, role) for role in PROFESSIONAL_ROLES])
        specialisms = [s.strip() for s in ask("Specialisms (comma separated)").split(",") if s.strip()]
        professional = self.app.staff.add_professional(self.app.user, first_name, last_name, role, specialisms)
        success(f"Added {professional.full_name} with id {professional.id}.")

    def toggle_professional(self):
        professional_id = ask_number("Professional id")
        active = confirm("Make active?")
        self.app.staff.set_professional_active(self.app.user, professional_id, active)
        success("Saved.")

    def add_availability(self):
        professional_id = ask_number("Professional id")
        day = ask_date("Date")
        start = ask("Start time (HH:MM)", "09:00")
        end = ask("End time (HH:MM)", "12:30")
        self.app.staff.add_availability(self.app.user, professional_id, day, start, end)
        success("Availability added.")

    def add_service_to_professional(self):
        professional_id = ask_number("Professional id")
        services = self.app.staff.list_services(self.app.user)
        service = choose("Service", [(s.service_name, s) for s in services])
        self.app.staff.add_service_to_professional(self.app.user, professional_id, service.id)
        success("Service added to professional.")

    def list_services(self):
        services = self.app.staff.list_services(self.app.user, active_only=False)
        rows = [
            {"id": s.id, "service": s.service_name, "minutes": s.duration_minutes,
             "description": s.description, "active": "yes" if s.is_active else "no"}
            for s in services
        ]
        show_table("Services", rows)

    def add_service(self):
        name = ask("Service name", required=True)
        minutes = ask_number("Duration in minutes", 15)
        description = ask("Description")
        service = self.app.staff.add_service(self.app.user, name, minutes, description)
        success(f"Added service {service.service_name}.")

    def toggle_service(self):
        service_id = ask_number("Service id")
        active = confirm("Make active?")
        self.app.staff.set_service_active(self.app.user, service_id, active)
        success("Saved.")
