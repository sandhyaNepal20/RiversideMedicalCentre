from dataclasses import dataclass
from functools import wraps
from typing import Optional

from riverside.errors import PermissionDeniedError

ROLE_PERMISSIONS = {
    "admin": {
        "patients.view",
        "patients.edit",
        "patients.delete",
        "appointments.view",
        "appointments.book",
        "appointments.update",
        "staff.manage",
        "reports.view",
        "users.manage",
        "audit.view",
    },
    "receptionist": {
        "patients.view",
        "patients.edit",
        "appointments.view",
        "appointments.book",
        "appointments.update",
        "reports.view",
    },
    "clinician": {
        "patients.view",
        "appointments.view",
        "appointments.update",
        "records.view",
        "records.write",
    },
}


@dataclass(frozen=True)
class CurrentUser:
    """The logged in user. Passed into every business method."""

    id: int
    username: str
    role: str
    professional_id: Optional[int] = None

    def can(self, permission):
        return permission in ROLE_PERMISSIONS.get(self.role, set())


def require(user, permission):
    if user is None or not user.can(permission):
        raise PermissionDeniedError("You do not have permission to do that.")


def requires(permission):
    """Decorator for service methods that take the logged in user as their first argument."""

    def decorator(method):
        @wraps(method)
        def wrapper(self, user, *args, **kwargs):
            require(user, permission)
            return method(self, user, *args, **kwargs)

        return wrapper

    return decorator
