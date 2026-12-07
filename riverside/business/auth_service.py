from datetime import datetime, timedelta

from riverside.business.permissions import CurrentUser, requires
from riverside.config import LOCKOUT_MINUTES, MAX_FAILED_LOGINS, MIN_PASSWORD_LENGTH
from riverside.database.models import USER_ROLES, User
from riverside.errors import AuthenticationError, NotFoundError, ValidationError
from riverside.passwords import hash_password, verify_password

LOGIN_FAILED = "Invalid username or password."


def check_password_strength(password):
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValidationError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")
    if password.isalpha() or password.isdigit():
        raise ValidationError("Password must contain both letters and numbers.")


class AuthService:
    def __init__(self, database, clock=datetime.now):
        self.database = database
        self.clock = clock

    def has_users(self):
        with self.database.unit_of_work() as uow:
            return len(uow.users.list_users()) > 0

    def create_first_admin(self, username, password):
        """Creates the first admin account. Only works while there are no users, so it cannot get round the login."""
        username = (username or "").strip().lower()
        if len(username) < 3:
            raise ValidationError("Username must be at least 3 characters.")
        check_password_strength(password)

        with self.database.unit_of_work() as uow:
            if uow.users.list_users():
                raise ValidationError("An account already exists. Log in and use the admin menu instead.")
            user = uow.users.add(User(username=username, password_hash=hash_password(password), role="admin"))
            uow.audit.record("create", user.id, user.username, "users", user.id, "first admin account")
            return user

    def login(self, username, password):
        """Check a username and password. Locks the account after too many failures."""
        username = (username or "").strip().lower()
        now = self.clock()
        problem = None

        with self.database.unit_of_work() as uow:
            user = uow.users.get_by_username(username)

            if user is None or not user.is_active:
                problem = LOGIN_FAILED
                uow.audit.record("login_failed", username=username, details="unknown or inactive user")
            elif user.locked_until and user.locked_until > now:
                problem = f"Account is locked until {user.locked_until:%H:%M}."
                uow.audit.record("login_blocked", user_id=user.id, username=username, details="account locked")
            elif not verify_password(password, user.password_hash):
                user.failed_logins += 1
                problem = LOGIN_FAILED
                if user.failed_logins >= MAX_FAILED_LOGINS:
                    user.locked_until = now + timedelta(minutes=LOCKOUT_MINUTES)
                    problem = f"Too many failed attempts. Account locked for {LOCKOUT_MINUTES} minutes."
                uow.audit.record("login_failed", user_id=user.id, username=username, details=f"attempt {user.failed_logins}")
            else:
                user.failed_logins = 0
                user.locked_until = None
                user.last_login_at = now
                uow.audit.record("login", user_id=user.id, username=username)
                current_user = CurrentUser(user.id, user.username, user.role, user.professional_id)

        if problem:
            raise AuthenticationError(problem)
        return current_user

    @requires("users.manage")
    def create_user(self, actor, username, password, role, professional_id=None):
        username = (username or "").strip().lower()
        if len(username) < 3:
            raise ValidationError("Username must be at least 3 characters.")
        if role not in USER_ROLES:
            raise ValidationError(f"Role must be one of: {', '.join(USER_ROLES)}.")
        if role == "clinician" and professional_id is None:
            raise ValidationError("A clinician account must be linked to a healthcare professional.")
        check_password_strength(password)

        with self.database.unit_of_work() as uow:
            if uow.users.get_by_username(username):
                raise ValidationError("That username is already taken.")
            if professional_id is not None and uow.professionals.get(professional_id) is None:
                raise NotFoundError("Healthcare professional not found.")
            user = uow.users.add(
                User(
                    username=username,
                    password_hash=hash_password(password),
                    role=role,
                    professional_id=professional_id,
                )
            )
            uow.audit.record("create", actor.id, actor.username, "users", user.id, f"role={role}")
            return user

    @requires("users.manage")
    def unlock_user(self, actor, username):
        with self.database.unit_of_work() as uow:
            user = uow.users.get_by_username(username.strip().lower())
            if user is None:
                raise NotFoundError("User not found.")
            uow.users.update(user, failed_logins=0, locked_until=None)
            uow.audit.record("unlock", actor.id, actor.username, "users", user.id)
            return user

    @requires("users.manage")
    def set_active(self, actor, username, active):
        with self.database.unit_of_work() as uow:
            user = uow.users.get_by_username(username.strip().lower())
            if user is None:
                raise NotFoundError("User not found.")
            if user.id == actor.id and not active:
                raise ValidationError("You cannot deactivate your own account.")
            uow.users.update(user, is_active=active)
            uow.audit.record("activate" if active else "deactivate", actor.id, actor.username, "users", user.id)
            return user

    def change_password(self, actor, old_password, new_password):
        check_password_strength(new_password)
        with self.database.unit_of_work() as uow:
            user = uow.users.get(actor.id)
            if not verify_password(old_password, user.password_hash):
                raise AuthenticationError("Current password is incorrect.")
            uow.users.update(user, password_hash=hash_password(new_password))
            uow.audit.record("change_password", actor.id, actor.username, "users", user.id)

    @requires("users.manage")
    def list_users(self, actor):
        with self.database.unit_of_work() as uow:
            return uow.users.list_users()

    @requires("audit.view")
    def recent_activity(self, actor, limit=50):
        with self.database.unit_of_work() as uow:
            return uow.audit.recent(limit)
