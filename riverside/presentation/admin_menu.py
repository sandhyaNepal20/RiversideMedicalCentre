from riverside.database.models import USER_ROLES
from riverside.presentation.console import (
    ask,
    ask_number,
    ask_password,
    choose,
    confirm,
    run_menu,
    show_table,
    success,
)


class AdminMenu:
    def __init__(self, app):
        self.app = app

    def show(self):
        run_menu(
            "User accounts and audit",
            [
                ("List users", self.list_users),
                ("Create user", self.create_user),
                ("Unlock user", self.unlock_user),
                ("Activate or deactivate user", self.toggle_user),
                ("Recent activity (audit log)", self.audit_log),
            ],
        )

    def list_users(self):
        rows = [
            {
                "id": u.id,
                "username": u.username,
                "role": u.role,
                "professional_id": u.professional_id,
                "active": "yes" if u.is_active else "no",
                "failed_logins": u.failed_logins,
                "locked_until": u.locked_until and f"{u.locked_until:%Y-%m-%d %H:%M}",
                "last_login": u.last_login_at and f"{u.last_login_at:%Y-%m-%d %H:%M}",
            }
            for u in self.app.auth.list_users(self.app.user)
        ]
        show_table("Users", rows)

    def create_user(self):
        username = ask("Username", required=True)
        role = choose("Role", [(role, role) for role in USER_ROLES])
        professional_id = ask_number("Professional id") if role == "clinician" else None
        password = ask_password("Password (8+ characters, letters and numbers)")
        user = self.app.auth.create_user(self.app.user, username, password, role, professional_id)
        success(f"Created user {user.username}.")

    def unlock_user(self):
        username = ask("Username", required=True)
        self.app.auth.unlock_user(self.app.user, username)
        success("Account unlocked.")

    def toggle_user(self):
        username = ask("Username", required=True)
        active = confirm("Make active?")
        self.app.auth.set_active(self.app.user, username, active)
        success("Saved.")

    def audit_log(self):
        rows = [
            {
                "when": f"{entry.created_at:%Y-%m-%d %H:%M:%S}",
                "user": entry.username,
                "action": entry.action,
                "table": entry.table_name,
                "record": entry.record_id,
                "details": entry.details,
            }
            for entry in self.app.auth.recent_activity(self.app.user)
        ]
        show_table("Recent activity", rows)
