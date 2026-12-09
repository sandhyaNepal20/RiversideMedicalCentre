import unittest
from datetime import datetime, timedelta

from riverside.business.auth_service import AuthService
from riverside.business.permissions import CurrentUser
from riverside.errors import AuthenticationError, PermissionDeniedError, ValidationError
from riverside.passwords import hash_password, verify_password
from tests.base import PASSWORD, DatabaseTestCase, PracticeTestCase


class PasswordTests(unittest.TestCase):
    def test_password_is_hashed_with_salt(self):
        first = hash_password("Secret123")
        second = hash_password("Secret123")
        self.assertNotIn("Secret123", first)
        self.assertNotEqual(first, second)
        self.assertTrue(verify_password("Secret123", first))
        self.assertFalse(verify_password("secret123", first))


class PermissionTests(unittest.TestCase):
    def test_role_permissions(self):
        cases = [
            ("admin", "users.manage", True),
            ("admin", "records.view", False),
            ("receptionist", "appointments.book", True),
            ("receptionist", "records.view", False),
            ("receptionist", "patients.delete", False),
            ("clinician", "records.write", True),
            ("clinician", "appointments.book", False),
            ("clinician", "reports.view", False),
        ]
        for role, permission, allowed in cases:
            with self.subTest(role=role, permission=permission):
                self.assertIs(CurrentUser(1, "someone", role).can(permission), allowed)


class LoginTests(PracticeTestCase):
    def test_login_succeeds_with_correct_password(self):
        self.assertEqual(self.auth.login("reception", PASSWORD).role, "receptionist")

    def test_login_is_not_case_sensitive_for_username(self):
        self.assertEqual(self.auth.login("  Reception ", PASSWORD).username, "reception")

    def test_login_fails_with_same_message(self):
        cases = [
            ("reception", "wrong"),
            ("nobody", PASSWORD),
            ("' OR '1'='1", "' OR '1'='1"),
            ("admin'--", "anything"),
        ]
        for username, password in cases:
            with self.subTest(username=username):
                with self.assertRaises(AuthenticationError) as problem:
                    self.auth.login(username, password)
                self.assertEqual(str(problem.exception), "Invalid username or password.")

    def test_account_locks_after_five_failures(self):
        now = datetime(2030, 1, 7, 10, 0)
        auth = AuthService(self.database, clock=lambda: now)
        for _ in range(4):
            with self.assertRaises(AuthenticationError):
                auth.login("reception", "wrong")
        with self.assertRaises(AuthenticationError) as problem:
            auth.login("reception", "wrong")
        self.assertIn("locked", str(problem.exception))
        with self.assertRaises(AuthenticationError):
            auth.login("reception", PASSWORD)

    def test_lock_expires(self):
        clock = {"now": datetime(2030, 1, 7, 10, 0)}
        auth = AuthService(self.database, clock=lambda: clock["now"])
        for _ in range(5):
            with self.assertRaises(AuthenticationError):
                auth.login("reception", "wrong")
        clock["now"] += timedelta(minutes=16)
        self.assertEqual(auth.login("reception", PASSWORD).username, "reception")

    def test_failed_and_successful_logins_are_audited(self):
        with self.assertRaises(AuthenticationError):
            self.auth.login("reception", "wrong")
        self.auth.login("reception", PASSWORD)
        actions = [entry.action for entry in self.auth.recent_activity(self.admin)]
        self.assertEqual(actions[:2], ["login", "login_failed"])

    def test_inactive_user_cannot_log_in(self):
        self.auth.set_active(self.admin, "reception", False)
        with self.assertRaises(AuthenticationError):
            self.auth.login("reception", PASSWORD)


class UserManagementTests(PracticeTestCase):
    def test_receptionist_cannot_create_users(self):
        with self.assertRaises(PermissionDeniedError):
            self.auth.create_user(self.reception, "newuser", "Password123", "receptionist")

    def test_weak_passwords_are_rejected(self):
        for password in ["short1", "lettersonly", "1234567890"]:
            with self.subTest(password=password):
                with self.assertRaises(ValidationError):
                    self.auth.create_user(self.admin, "newuser", password, "receptionist")

    def test_admin_creates_user_who_can_log_in(self):
        self.auth.create_user(self.admin, "NewDesk", "Desk12345", "receptionist")
        self.assertEqual(self.auth.login("newdesk", "Desk12345").role, "receptionist")


if __name__ == "__main__":
    unittest.main()


class FirstAdminTests(DatabaseTestCase):
    def test_empty_database_gets_first_admin_who_can_log_in(self):
        auth = AuthService(self.database)
        self.assertFalse(auth.has_users())
        auth.create_first_admin("Manager", "Start2026")
        self.assertTrue(auth.has_users())
        user = auth.login("manager", "Start2026")
        self.assertEqual(user.role, "admin")

    def test_first_admin_cannot_be_created_twice(self):
        auth = AuthService(self.database)
        auth.create_first_admin("manager", "Start2026")
        with self.assertRaises(ValidationError):
            auth.create_first_admin("intruder", "Start2026")

    def test_first_admin_needs_a_strong_password(self):
        auth = AuthService(self.database)
        with self.assertRaises(ValidationError):
            auth.create_first_admin("manager", "short")
        self.assertFalse(auth.has_users())
