import tkinter as tk
from tkinter import ttk

from riverside.business.appointment_service import AppointmentService
from riverside.business.auth_service import AuthService
from riverside.business.patient_service import PatientService
from riverside.business.record_service import RecordService
from riverside.business.report_service import ReportService
from riverside.business.staff_service import StaffService
from riverside.errors import RiversideError
from riverside.presentation.admin_page import AdminPage
from riverside.presentation.appointment_page import AppointmentPage
from riverside.presentation.clinical_page import ClinicalPage
from riverside.presentation.patient_page import PatientPage
from riverside.presentation.report_page import ReportPage
from riverside.presentation.staff_page import StaffPage
from riverside.presentation import widgets
from riverside.presentation.widgets import Field, ask_form, error, safely, success

SIDEBAR = "#1f3b57"
SIDEBAR_HOVER = "#2c5274"
SIDEBAR_ACTIVE = "#3d6f99"


class RiversideApp:
    """Tkinter front end. Talks only to the business layer, never to the database."""

    def __init__(self, database, login_hint=""):
        self.auth = AuthService(database)
        self.patients = PatientService(database)
        self.staff = StaffService(database)
        self.appointments = AppointmentService(database)
        self.records = RecordService(database)
        self.reports = ReportService(database)
        self.user = None
        self.login_hint = login_hint

        self.root = tk.Tk()
        self.root.title("Riverside Medical Centre")
        self.root.geometry("1150x700")
        self.root.minsize(900, 550)
        ttk.Style(self.root).configure("Title.TLabel", font=("Segoe UI", 18, "bold"))
        widgets.main_window = self.root
        self.screen = None
        self.pages = {}
        self.menu_buttons = {}

        if self.auth.has_users():
            self.show_login()
        else:
            self.show_first_admin()

    def run(self):
        self.root.mainloop()

    def new_screen(self):
        if self.screen is not None:
            self.screen.destroy()
        self.screen = ttk.Frame(self.root, padding=20)
        return self.screen

    def add_title(self, frame, subtitle):
        ttk.Label(frame, text="Riverside Medical Centre", style="Title.TLabel").pack(pady=(30, 4))
        ttk.Label(frame, text=subtitle).pack(pady=(0, 4))
        ttk.Label(frame, text="Synthetic data only. Do not enter real patient information.",
                  foreground="#a33").pack(pady=(0, 16))

    def show_first_admin(self):
        """An empty database has no accounts, so the first admin is created here before anyone can log in."""
        frame = self.new_screen()
        frame.pack(fill="both", expand=True)
        self.add_title(frame, "The database is empty. Create the first admin account to log in.")
        form = ttk.Frame(frame)
        form.pack()
        username = tk.StringVar(value="admin")
        password = tk.StringVar()
        repeat = tk.StringVar()
        for row, (label, variable, hidden) in enumerate([("Admin username", username, False),
                                                         ("Admin password", password, True),
                                                         ("Repeat password", repeat, True)]):
            ttk.Label(form, text=label).grid(row=row, column=0, sticky="w", padx=(0, 10), pady=4)
            ttk.Entry(form, textvariable=variable, width=30, show="*" if hidden else "").grid(row=row, column=1)

        def create():
            if password.get() != repeat.get():
                error("The passwords do not match.")
                return
            self.auth.create_first_admin(username.get(), password.get())
            success("Admin account created. Log in, then add services, professionals, users and patients.")
            self.show_login()

        ttk.Button(frame, text="Create admin account", command=safely(create)).pack(pady=12)

    def show_login(self):
        frame = self.new_screen()
        frame.pack(fill="both", expand=True)
        self.add_title(frame, "Please log in")
        form = ttk.Frame(frame)
        form.pack()
        username = tk.StringVar()
        password = tk.StringVar()
        ttk.Label(form, text="Username").grid(row=0, column=0, sticky="w", padx=(0, 10), pady=4)
        username_box = ttk.Entry(form, textvariable=username, width=30)
        username_box.grid(row=0, column=1)
        ttk.Label(form, text="Password").grid(row=1, column=0, sticky="w", padx=(0, 10), pady=4)
        password_box = ttk.Entry(form, textvariable=password, width=30, show="*")
        password_box.grid(row=1, column=1)

        def log_in(*_):
            try:
                self.user = self.auth.login(username.get(), password.get())
            except RiversideError as problem:
                password.set("")
                error(str(problem))
                return
            self.show_main()

        ttk.Button(frame, text="Log in", command=log_in).pack(pady=12)
        username_box.bind("<Return>", lambda _: password_box.focus_set())
        password_box.bind("<Return>", log_in)
        if self.login_hint:
            ttk.Label(frame, text=self.login_hint, foreground="#555", justify="center").pack(pady=10)
        username_box.focus_set()

    def show_main(self):
        frame = self.new_screen()
        frame.configure(padding=0)
        frame.pack(fill="both", expand=True)

        sidebar = tk.Frame(frame, bg=SIDEBAR, width=220)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)
        tk.Label(sidebar, text="Riverside\nMedical Centre", bg=SIDEBAR, fg="white",
                 font=("Segoe UI", 14, "bold"), justify="left").pack(anchor="w", padx=16, pady=(18, 4))
        tk.Label(sidebar, text=f"{self.user.username} ({self.user.role})", bg=SIDEBAR, fg="#b8cce0",
                 font=("Segoe UI", 9)).pack(anchor="w", padx=16, pady=(0, 18))

        content = ttk.Frame(frame)
        content.pack(side="left", fill="both", expand=True)
        content.rowconfigure(0, weight=1)
        content.columnconfigure(0, weight=1)

        pages = []
        if self.user.can("patients.view"):
            pages.append(("Patients", PatientPage))
        if self.user.can("appointments.view"):
            pages.append(("Appointments", AppointmentPage))
        if self.user.can("records.write"):
            pages.append(("My clinic", ClinicalPage))
        if self.user.can("reports.view"):
            pages.append(("Reports", ReportPage))
        if self.user.can("staff.manage"):
            pages.append(("Staff and services", StaffPage))
        if self.user.can("users.manage"):
            pages.append(("User accounts and audit", AdminPage))

        self.pages = {}
        self.menu_buttons = {}
        for title, page_class in pages:
            page = page_class(content, self)
            page.grid(row=0, column=0, sticky="nsew")
            self.pages[title] = page
            self.menu_buttons[title] = self.sidebar_button(sidebar, title, lambda name=title: self.show_page(name))

        self.sidebar_button(sidebar, "Log out", self.log_out, side="bottom")
        self.sidebar_button(sidebar, "Change my password", safely(self.change_password), side="bottom")
        self.show_page(pages[0][0])

    def sidebar_button(self, sidebar, text, command, side="top"):
        button = tk.Button(sidebar, text=text, command=command, anchor="w", relief="flat", bd=0,
                           bg=SIDEBAR, fg="white", activebackground=SIDEBAR_HOVER, activeforeground="white",
                           font=("Segoe UI", 10), padx=16, pady=9, cursor="hand2")
        button.pack(side=side, fill="x", pady=(0, 8) if side == "bottom" else 0)
        button.bind("<Enter>", lambda _: button.configure(bg=SIDEBAR_HOVER)
                    if button.cget("bg") != SIDEBAR_ACTIVE else None)
        button.bind("<Leave>", lambda _: button.configure(bg=SIDEBAR)
                    if button.cget("bg") != SIDEBAR_ACTIVE else None)
        return button

    def show_page(self, title):
        """Bring a page to the front and highlight its sidebar button."""
        for name, button in self.menu_buttons.items():
            button.configure(bg=SIDEBAR_ACTIVE if name == title else SIDEBAR)
        page = self.pages[title]
        page.tkraise()
        return page

    def log_out(self):
        self.user = None
        self.show_login()

    def change_password(self):
        values = ask_form(self.root, "Change my password", [
            Field("old_password", "Current password", kind="password", required=True),
            Field("new_password", "New password", kind="password", required=True),
            Field("repeat", "Repeat new password", kind="password", required=True),
        ])
        if not values:
            return
        if values["new_password"] != values["repeat"]:
            error("The new passwords do not match.")
            return
        self.auth.change_password(self.user, values["old_password"], values["new_password"])
        success("Password changed.")
