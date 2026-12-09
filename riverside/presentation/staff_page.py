from riverside.database.models import PROFESSIONAL_ROLES
from riverside.presentation.widgets import Field, Page, safely, success, to_date, whole_number


class StaffPage(Page):
    buttons_per_row = 4

    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.showing = ""
        self.add_button("List professionals", self.list_professionals)
        self.add_button("Add professional", self.add_professional)
        self.add_button("Activate or deactivate professional", self.toggle_professional)
        self.add_button("Add availability", self.add_availability)
        self.add_button("Give a professional a service", self.add_service_to_professional)
        self.add_button("List services", self.list_services)
        self.add_button("Add service", self.add_service)
        self.add_button("Activate or deactivate service", self.toggle_service)
        safely(self.list_professionals)()

    def id_if_showing(self, showing):
        """The id of the selected row, if the table is showing that kind of thing."""
        return self.table.selected("id") if self.showing == showing else ""

    def professional_field(self):
        return Field("professional_id", "Professional id", self.id_if_showing("professionals"), required=True)

    def list_professionals(self):
        professionals = self.app.staff.list_professionals(self.user, active_only=False)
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
        self.showing = "professionals"
        self.show_rows("Healthcare professionals", rows, menu_actions=[
            ("Add availability", self.add_availability),
            ("Give a service", self.add_service_to_professional),
            ("-", None),
            ("Activate", lambda: self.set_professional(True)),
            ("Deactivate", lambda: self.set_professional(False)),
        ])

    def set_professional(self, active):
        self.app.staff.set_professional_active(self.user, self.selected_id(), active)
        success("Saved.")
        self.list_professionals()

    def set_service(self, active):
        self.app.staff.set_service_active(self.user, self.selected_id(), active)
        success("Saved.")
        self.list_services()

    def add_professional(self):
        values = self.ask("Add professional", [
            Field("first_name", "First name", required=True),
            Field("last_name", "Last name", required=True),
            Field("role", "Role", kind="choice", options=[(role, role) for role in PROFESSIONAL_ROLES]),
            Field("specialisms", "Specialisms (comma separated)"),
        ])
        if not values:
            return
        specialisms = [s.strip() for s in values["specialisms"].split(",") if s.strip()]
        professional = self.app.staff.add_professional(
            self.user, values["first_name"], values["last_name"], values["role"], specialisms
        )
        success(f"Added {professional.full_name} with id {professional.id}.")
        self.list_professionals()

    def toggle_professional(self):
        values = self.ask("Activate or deactivate professional", [
            self.professional_field(),
            Field("active", "Active", True, kind="check"),
        ])
        if not values:
            return
        professional_id = whole_number(values["professional_id"], "Professional id")
        self.app.staff.set_professional_active(self.user, professional_id, values["active"])
        success("Saved.")
        self.list_professionals()

    def add_availability(self):
        values = self.ask("Add availability", [
            self.professional_field(),
            Field("day", "Date (YYYY-MM-DD)", kind="date", required=True),
            Field("start", "Start time (HH:MM)", "09:00", required=True),
            Field("end", "End time (HH:MM)", "12:30", required=True),
        ])
        if not values:
            return
        professional_id = whole_number(values["professional_id"], "Professional id")
        self.app.staff.add_availability(
            self.user, professional_id, to_date(values["day"]), values["start"], values["end"]
        )
        success("Availability added.")

    def add_service_to_professional(self):
        services = self.app.staff.list_services(self.user)
        values = self.ask("Give a professional a service", [
            self.professional_field(),
            Field("service", "Service", kind="choice", options=[(s.service_name, s) for s in services]),
        ])
        if not values:
            return
        professional_id = whole_number(values["professional_id"], "Professional id")
        self.app.staff.add_service_to_professional(self.user, professional_id, values["service"].id)
        success("Service added to professional.")
        self.list_professionals()

    def list_services(self):
        services = self.app.staff.list_services(self.user, active_only=False)
        rows = [
            {"id": s.id, "service": s.service_name, "minutes": s.duration_minutes,
             "description": s.description, "active": "yes" if s.is_active else "no"}
            for s in services
        ]
        self.showing = "services"
        self.show_rows("Services", rows, menu_actions=[
            ("Activate", lambda: self.set_service(True)),
            ("Deactivate", lambda: self.set_service(False)),
        ])

    def add_service(self):
        values = self.ask("Add service", [
            Field("name", "Service name", required=True),
            Field("minutes", "Duration in minutes", 15, required=True),
            Field("description", "Description"),
        ])
        if not values:
            return
        minutes = whole_number(values["minutes"], "Duration in minutes")
        service = self.app.staff.add_service(self.user, values["name"], minutes, values["description"])
        success(f"Added service {service.service_name}.")
        self.list_services()

    def toggle_service(self):
        values = self.ask("Activate or deactivate service", [
            Field("service_id", "Service id", self.id_if_showing("services"), required=True),
            Field("active", "Active", True, kind="check"),
        ])
        if not values:
            return
        service_id = whole_number(values["service_id"], "Service id")
        self.app.staff.set_service_active(self.user, service_id, values["active"])
        success("Saved.")
        self.list_services()
