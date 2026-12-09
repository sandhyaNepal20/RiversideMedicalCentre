import tkinter as tk
from tkinter import ttk

from riverside.presentation.widgets import (
    Field,
    Page,
    ask_form,
    confirm,
    info,
    safely,
    show_window,
    success,
    to_date,
    whole_number,
)


def patient_rows(patients):
    return [
        {
            "id": p.id,
            "nhs_number": p.nhs_number,
            "name": p.full_name,
            "date_of_birth": p.date_of_birth,
            "postcode": p.postcode,
            "active": "yes" if p.is_active else "no",
        }
        for p in patients
    ]


def pick_patient(app, parent):
    """Search for a patient and let the user pick one. Returns the patient id or None."""
    values = ask_form(parent, "Find patient", [Field("term", "Name, postcode or NHS number", required=True)])
    if not values:
        return None
    patients = app.patients.search(app.user, values["term"])
    if not patients:
        info("No matching patients.")
        return None
    options = [(f"{p.full_name}  |  born {p.date_of_birth}  |  NHS {p.nhs_number}  |  id {p.id}", p.id)
               for p in patients]
    values = ask_form(parent, "Choose patient", [Field("patient_id", "Patient", kind="choice", options=options)])
    return values and values["patient_id"]


def show_patient(parent, app, patient_id):
    """Open a window with a patient's details and appointment history."""
    patient = app.patients.get(app.user, patient_id)
    history = app.patients.history(app.user, patient_id)
    columns = ["id", "date", "time", "service", "professional", "status", "outcome"]
    if app.user.can("records.view"):
        columns.append("notes")
    text = (
        f"{patient.full_name}\n"
        f"NHS number: {patient.nhs_number}    Date of birth: {patient.date_of_birth}\n"
        f"Address: {patient.address_line or ''}, {patient.city or ''} {patient.postcode or ''}\n"
        f"Phone: {patient.phone or '-'}    Email: {patient.email or '-'}\n"
        f"Registered: {patient.registration_date}    Active: {'yes' if patient.is_active else 'no'}\n\n"
        f"Appointment history"
    )
    show_window(parent, patient.full_name, history, columns, text)


class PatientPage(Page):
    def __init__(self, parent, app):
        super().__init__(parent, app)
        self.term = tk.StringVar()
        self.include_inactive = tk.BooleanVar(value=False)
        ttk.Label(self.top, text="Search by name, postcode or NHS number:").pack(side="left")
        search_box = ttk.Entry(self.top, textvariable=self.term, width=35)
        search_box.pack(side="left", padx=6)
        search_box.bind("<Return>", safely(self.search))
        ttk.Checkbutton(self.top, text="Include inactive", variable=self.include_inactive).pack(side="left")
        ttk.Button(self.top, text="Search", command=safely(self.search)).pack(side="left", padx=6)

        self.add_button("View patient and history", self.view)
        if self.user.can("patients.edit"):
            self.add_button("Register new patient", self.register)
            self.add_button("Update contact details", self.update_contact)
            self.add_button("Deactivate patient", self.deactivate)
            self.add_button("Reactivate patient", self.reactivate)
        if self.user.can("patients.delete"):
            self.add_button("Delete patient registered by mistake", self.delete)
        self.show_rows("Search for a patient, then select a row", [])

    def search(self):
        if not self.term.get().strip():
            info("Type something to search for.")
            return
        patients = self.app.patients.search(self.user, self.term.get().strip(), self.include_inactive.get())
        self.show_rows("Patients", patient_rows(patients), open_action=self.view_selected,
                       menu_actions=self.row_actions())

    def row_actions(self):
        actions = [("View patient and history", self.view_selected)]
        if self.user.can("appointments.book"):
            actions.append(("Book appointment for this patient", self.book_selected))
        if self.user.can("patients.edit"):
            actions += [
                ("-", None),
                ("Update contact details", lambda: self.update_contact(self.selected_id())),
                ("Deactivate patient", lambda: self.deactivate(self.selected_id())),
                ("Reactivate patient", lambda: self.reactivate(self.selected_id())),
            ]
        if self.user.can("patients.delete"):
            actions.append(("Delete patient registered by mistake", lambda: self.delete(self.selected_id())))
        return actions

    def view_selected(self):
        show_patient(self, self.app, self.selected_id())

    def book_selected(self):
        self.app.show_page("Appointments").book(self.selected_id())

    def refresh(self):
        if self.term.get().strip():
            self.search()

    def ask_patient_id(self, title):
        values = self.ask(title, [Field("patient_id", "Patient id", self.table.selected("id"), required=True)])
        return values and whole_number(values["patient_id"], "Patient id")

    def view(self):
        patient_id = self.ask_patient_id("View patient")
        if patient_id:
            show_patient(self, self.app, patient_id)

    def register(self):
        values = self.ask(
            "Register patient",
            [
                Field("nhs_number", "NHS number", required=True),
                Field("first_name", "First name", required=True),
                Field("last_name", "Last name", required=True),
                Field("date_of_birth", "Date of birth (YYYY-MM-DD)", kind="date", required=True),
                Field("address_line", "Address line"),
                Field("city", "Town or city"),
                Field("postcode", "Postcode"),
                Field("phone", "Phone (11 digits)", kind="phone"),
                Field("email", "Email"),
            ],
            note="Use a synthetic NHS number in the 999 range, for example 9990000018.",
        )
        if not values:
            return
        values["date_of_birth"] = to_date(values["date_of_birth"])
        patient = self.app.patients.register(self.user, **values)
        success(f"Registered {patient.full_name} with id {patient.id}.")
        self.term.set(patient.nhs_number)
        self.search()

    def update_contact(self, patient_id=None):
        patient_id = patient_id or self.ask_patient_id("Update contact details")
        if not patient_id:
            return
        patient = self.app.patients.get(self.user, patient_id)
        labels = [("address_line", "Address line"), ("city", "Town or city"), ("postcode", "Postcode"),
                  ("phone", "Phone"), ("email", "Email")]
        fields = [Field(name, label, getattr(patient, name) or "", kind="phone" if name == "phone" else "text")
                  for name, label in labels]
        values = self.ask(f"Contact details for {patient.full_name}", fields)
        if not values:
            return
        changes = {}
        for name, _ in labels:
            if values[name] != (getattr(patient, name) or ""):
                changes[name] = values[name]
        if not changes:
            info("Nothing changed.")
            return
        self.app.patients.update_contact(self.user, patient_id, **changes)
        success("Contact details updated.")
        self.refresh()

    def deactivate(self, patient_id=None):
        patient_id = patient_id or self.ask_patient_id("Deactivate patient")
        if not patient_id or not confirm("Deactivate this patient and cancel future appointments?"):
            return
        cancelled = self.app.patients.deactivate(self.user, patient_id)
        success(f"Patient deactivated. {cancelled} future appointment(s) cancelled.")
        self.refresh()

    def reactivate(self, patient_id=None):
        patient_id = patient_id or self.ask_patient_id("Reactivate patient")
        if not patient_id:
            return
        self.app.patients.reactivate(self.user, patient_id)
        success("Patient reactivated.")
        self.refresh()

    def delete(self, patient_id=None):
        patient_id = patient_id or self.ask_patient_id("Delete patient")
        if not patient_id or not confirm("Permanently delete this patient?"):
            return
        self.app.patients.delete(self.user, patient_id)
        success("Patient deleted.")
        self.refresh()
