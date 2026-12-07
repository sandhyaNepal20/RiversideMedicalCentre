class RiversideError(Exception):
    """Base class for problems that should be shown to the user."""


class ValidationError(RiversideError):
    pass


class NotFoundError(RiversideError):
    pass


class PermissionDeniedError(RiversideError):
    pass


class AuthenticationError(RiversideError):
    pass


class BookingConflictError(RiversideError):
    pass


class DataIntegrityError(RiversideError):
    """Raised when SQLite rejects a change because of a constraint."""

    def __init__(self, message, constraint=None):
        super().__init__(message)
        self.constraint = constraint


class DatabaseUnavailableError(RiversideError):
    pass
