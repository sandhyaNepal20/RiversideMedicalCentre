from datetime import date, timedelta

import tkinter as tk
from tkinter import ttk

from riverside.errors import RiversideError
from riverside.presentation.widgets import BG, BORDER, CARD, MUTED, PRIMARY, TEXT, error

CARD_COLOURS = ["#1f3b57", "#3d6f99", "#5b7fa6", "#8fb3d9", "#64748b", "#a8c4de"]

STATUS_ORDER = ["Scheduled", "Completed", "NoShow", "Cancelled"]


class DashboardPage(ttk.Frame):
    """Landing page: a welcome header and summary cards that refresh each time it is shown."""

    def __init__(self, parent, app):
        super().__init__(parent, padding=(20, 16))
        self.app = app
        self.cards = {}

        header = ttk.Frame(self)
        header.pack(fill="x", pady=(0, 14))
        self.welcome = ttk.Label(header, text="", style="Heading.TLabel")
        self.welcome.pack(anchor="w")
        self.date_label = ttk.Label(header, text="", style="Muted.TLabel")
        self.date_label.pack(anchor="w", pady=(2, 0))
        ttk.Button(header, text="Refresh", style="Soft.TButton",
                   command=self.refresh).pack(side="right")

        self.cards_area = tk.Frame(self, bg=BG)
        self.cards_area.pack(fill="both", expand=True)
        for column in range(3):
            self.cards_area.columnconfigure(column, weight=1, uniform="cards")

        self.build_cards()

    @property
    def user(self):
        return self.app.user

    def add_card(self, key, title, accent, position):
        card = tk.Frame(self.cards_area, bg=CARD, highlightthickness=1, highlightbackground=BORDER)
        card.grid(row=position // 3, column=position % 3, sticky="nsew", padx=6, pady=6)
        tk.Frame(card, bg=accent, height=4).pack(fill="x")
        inner = tk.Frame(card, bg=CARD, padx=16, pady=14)
        inner.pack(fill="both", expand=True)
        tk.Label(inner, text=title.upper(), bg=CARD, fg=MUTED,
                 font=("Segoe UI", 9, "bold")).pack(anchor="w")
        number = tk.Label(inner, text="—", bg=CARD, fg=PRIMARY,
                          font=("Segoe UI", 26, "bold"))
        number.pack(anchor="w", pady=(4, 0))
        sub = tk.Label(inner, text="", bg=CARD, fg=MUTED, font=("Segoe UI", 9))
        sub.pack(anchor="w", pady=(2, 0))
        self.cards[key] = (number, sub)

    def build_cards(self):
        specs = []
        if self.user.can("patients.view"):
            specs.append(("patients", "Registered patients"))
        if self.user.can("appointments.view"):
            specs += [
                ("today", "Appointments today"),
                ("week", "Appointments this week"),
                ("professionals", "Healthcare professionals"),
                ("services", "Services offered"),
            ]
        for position, (key, title) in enumerate(specs):
            self.add_card(key, title, CARD_COLOURS[position % len(CARD_COLOURS)], position)

    def on_show(self):
        self.refresh()

    def refresh(self):
        user = self.user
        today = date.today()
        self.welcome.configure(text=f"Welcome back, {user.username}")
        self.date_label.configure(text=f"{user.role.capitalize()}  •  {today:%A, %d %B %Y}")

        stats = {}
        try:
            if user.can("patients.view"):
                stats["patients"] = (self.app.patients.count(user), "on the register")
            if user.can("appointments.view"):
                todays = self.app.appointments.day_list(user, today.isoformat())
                breakdown = self.status_breakdown(todays)
                stats["today"] = (len(todays), breakdown)
                week = todays[:]
                for offset in range(1, 7):
                    week += self.app.appointments.day_list(
                        user, (today + timedelta(days=offset)).isoformat())
                stats["week"] = (len(week), "next 7 days")
                stats["professionals"] = (
                    len(self.app.staff.list_professionals(user)), "on the team")
                stats["services"] = (len(self.app.staff.list_services(user)), "on offer")
        except RiversideError as problem:
            error(str(problem))
            return

        for key, (value, sub) in stats.items():
            number, sub_label = self.cards[key]
            number.configure(text=str(value))
            sub_label.configure(text=sub)

    @staticmethod
    def status_breakdown(appointments):
        counts = {status: 0 for status in STATUS_ORDER}
        for appointment in appointments:
            if appointment.status in counts:
                counts[appointment.status] += 1
        parts = [f"{count} {status.lower()}" for status, count in counts.items() if count]
        return "  ·  ".join(parts) if parts else "no appointments"
