from riverside.database.models import USER_ROLES
from riverside.presentation.widgets import Field, Page, safely, success, whole_number


class AdminPage(Page):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.showing = ""
        self.add_button("List users", self.list_users)
        self.add_button("Create user", self.create_user)
        self.add_button("Unlock user", self.unlock_user)
        self.add_button("Activate or deactivate user", self.toggle_user)
        self.add_button("Recent activity (audit log)", self.audit_log)
        safely(self.list_users)()

    def username_field(self):
        selected = self.table.selected("username") if self.showing == "users" else ""
        return Field("username", "Username", selected, required=True)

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
            for u in self.app.auth.list_users(self.user)
        ]
        self.showing = "users"
        self.show_rows("Users", rows, menu_actions=[
            ("Unlock", self.unlock_selected),
            ("-", None),
            ("Activate", lambda: self.set_selected_active(True)),
            ("Deactivate", lambda: self.set_selected_active(False)),
        ])

    def unlock_selected(self):
        self.app.auth.unlock_user(self.user, self.table.selected("username"))
        success("Account unlocked.")
        self.list_users()

    def set_selected_active(self, active):
        self.app.auth.set_active(self.user, self.table.selected("username"), active)
        success("Saved.")
        self.list_users()

    def create_user(self):
        values = self.ask("Create user", [
            Field("username", "Username", required=True),
            Field("role", "Role", kind="choice", options=[(role, role) for role in USER_ROLES]),
            Field("professional_id", "Professional id (clinicians only)"),
            Field("password", "Password", kind="password", required=True),
        ], note="Passwords need 8 or more characters with both letters and numbers.")
        if not values:
            return
        professional_id = None
        if values["role"] == "clinician" and values["professional_id"]:
            professional_id = whole_number(values["professional_id"], "Professional id")
        user = self.app.auth.create_user(
            self.user, values["username"], values["password"], values["role"], professional_id
        )
        success(f"Created user {user.username}.")
        self.list_users()

    def unlock_user(self):
        values = self.ask("Unlock user", [self.username_field()])
        if not values:
            return
        self.app.auth.unlock_user(self.user, values["username"])
        success("Account unlocked.")
        self.list_users()

    def toggle_user(self):
        values = self.ask("Activate or deactivate user", [
            self.username_field(),
            Field("active", "Active", True, kind="check"),
        ])
        if not values:
            return
        self.app.auth.set_active(self.user, values["username"], values["active"])
        success("Saved.")
        self.list_users()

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
            for entry in self.app.auth.recent_activity(self.user)
        ]
        self.showing = "audit"
        self.show_rows("Recent activity", rows)
