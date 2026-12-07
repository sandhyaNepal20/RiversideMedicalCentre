from datetime import date

from riverside.business import validation
from riverside.business.permissions import requires
from riverside.database.models import (
    PROFESSIONAL_ROLES,
    HealthcareProfessional,
    ProfessionalAvailability,
    Service,
    Specialism,
)
from riverside.errors import NotFoundError, ValidationError


class StaffService:
    """Healthcare professionals, their availability and the services they offer."""

    def __init__(self, database, today=date.today):
        self.database = database
        self.today = today

    @requires("appointments.view")
    def list_professionals(self, user, active_only=True):
        with self.database.unit_of_work() as uow:
            return uow.professionals.list_professionals(active_only)

    @requires("appointments.view")
    def professionals_for_service(self, user, service_id):
        with self.database.unit_of_work() as uow:
            return uow.professionals.providing_service(service_id)

    @requires("appointments.view")
    def list_services(self, user, active_only=True):
        with self.database.unit_of_work() as uow:
            return uow.services.list_services(active_only)

    @requires("staff.manage")
    def add_professional(self, user, first_name, last_name, role, specialisms=(), service_ids=()):
        if role not in PROFESSIONAL_ROLES:
            raise ValidationError(f"Role must be one of: {', '.join(PROFESSIONAL_ROLES)}.")
        professional = HealthcareProfessional(
            first_name=validation.clean_name(first_name, "First name"),
            last_name=validation.clean_name(last_name, "Last name"),
            role=role,
        )
        with self.database.unit_of_work() as uow:
            for name in specialisms:
                name = validation.clean_text(name, "Specialism", 100, required=True)
                specialism = uow.professionals.get_specialism(name) or Specialism(name=name)
                professional.specialisms.append(specialism)
            for service_id in service_ids:
                service = uow.services.get(service_id)
                if service is None:
                    raise NotFoundError(f"Service {service_id} not found.")
                professional.services.append(service)
            uow.professionals.add(professional)
            uow.audit.record("create", user.id, user.username, "healthcare_professionals", professional.id)
            return professional

    @requires("staff.manage")
    def set_professional_active(self, user, professional_id, active):
        with self.database.unit_of_work() as uow:
            professional = uow.professionals.get(professional_id)
            if professional is None:
                raise NotFoundError(f"Professional {professional_id} not found.")
            uow.professionals.update(professional, is_active=active)
            action = "activate" if active else "deactivate"
            uow.audit.record(action, user.id, user.username, "healthcare_professionals", professional_id)

    @requires("staff.manage")
    def add_service_to_professional(self, user, professional_id, service_id):
        with self.database.unit_of_work() as uow:
            if uow.professionals.get(professional_id) is None:
                raise NotFoundError(f"Professional {professional_id} not found.")
            if uow.services.get(service_id) is None:
                raise NotFoundError(f"Service {service_id} not found.")
            if uow.professionals.provides_service(professional_id, service_id):
                raise ValidationError("This professional already offers that service.")
            uow.professionals.add_service(professional_id, service_id)
            uow.audit.record("add_service", user.id, user.username, "professional_services", professional_id,
                             f"service={service_id}")

    @requires("staff.manage")
    def remove_service_from_professional(self, user, professional_id, service_id):
        with self.database.unit_of_work() as uow:
            uow.professionals.remove_service(professional_id, service_id)
            uow.audit.record("remove_service", user.id, user.username, "professional_services", professional_id,
                             f"service={service_id}")

    @requires("staff.manage")
    def add_service(self, user, service_name, duration_minutes, description=None):
        name = validation.clean_text(service_name, "Service name", 100, required=True)
        if not 5 <= duration_minutes <= 240:
            raise ValidationError("Duration must be between 5 and 240 minutes.")
        with self.database.unit_of_work() as uow:
            service = uow.services.add(
                Service(
                    service_name=name,
                    duration_minutes=duration_minutes,
                    description=validation.clean_text(description, "Description", 1000),
                )
            )
            uow.audit.record("create", user.id, user.username, "services", service.id)
            return service

    @requires("staff.manage")
    def set_service_active(self, user, service_id, active):
        with self.database.unit_of_work() as uow:
            service = uow.services.get(service_id)
            if service is None:
                raise NotFoundError(f"Service {service_id} not found.")
            uow.services.update(service, is_active=active)
            uow.audit.record("activate" if active else "deactivate", user.id, user.username, "services", service_id)

    @requires("appointments.view")
    def availability(self, user, professional_id, day):
        with self.database.unit_of_work() as uow:
            return uow.professionals.availability_on(professional_id, validation.parse_date(day))

    @requires("staff.manage")
    def add_availability(self, user, professional_id, day, start_time, end_time):
        day = validation.parse_date(day)
        start = validation.parse_time(start_time, "Start time")
        end = validation.parse_time(end_time, "End time")
        if start >= end:
            raise ValidationError("Start time must be before end time.")
        if day < self.today():
            raise ValidationError("Availability cannot be added for a past date.")

        with self.database.unit_of_work() as uow:
            if uow.professionals.get(professional_id) is None:
                raise NotFoundError(f"Professional {professional_id} not found.")
            for block in uow.professionals.availability_on(professional_id, day):
                if start < block.end_time and block.start_time < end:
                    raise ValidationError(
                        f"Overlaps existing availability {block.start_time:%H:%M}-{block.end_time:%H:%M}."
                    )
            block = uow.professionals.add_availability(
                ProfessionalAvailability(professional_id=professional_id, available_date=day,
                                         start_time=start, end_time=end)
            )
            uow.audit.record("create", user.id, user.username, "professional_availability", block.id)
            return block
