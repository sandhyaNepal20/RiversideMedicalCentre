from riverside.presentation.console import (
    ask,
    ask_date,
    ask_number,
    confirm,
    console,
    heading,
    info,
    run_menu,
    show_table,
    success,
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


def find_patient(app):
    """Search for a patient and return the id the user picks."""
    term = ask("Search by name, postcode or NHS number", required=True)
    patients = app.patients.search(app.user, term)
    show_table("Matching patients", patient_rows(patients))
    if not patients:
        return None
    return ask_number("Patient id")


class PatientMenu:
    def __init__(self, app):
        self.app = app

    def show(self):
        options = [("Search patients", self.search), ("View patient and history", self.view)]
        if self.app.user.can("patients.edit"):
            options += [
                ("Register new patient", self.register),
                ("Update contact details", self.update_contact),
                ("Deactivate patient", self.deactivate),
                ("Reactivate patient", self.reactivate),
            ]
        if self.app.user.can("patients.delete"):
            options.append(("Delete patient registered by mistake", self.delete))
        run_menu("Patients", options)

    def search(self):
        term = ask("Search by name, postcode or NHS number", required=True)
        include_inactive = confirm("Include inactive patients?")
        show_table("Patients", patient_rows(self.app.patients.search(self.app.user, term, include_inactive)))

    def view(self):
        patient_id = find_patient(self.app)
        if patient_id is None:
            return
        patient = self.app.patients.get(self.app.user, patient_id)
        heading(patient.full_name)
        console.print(f"NHS number: {patient.nhs_number}   Date of birth: {patient.date_of_birth}")
        console.print(f"Address: {patient.address_line or ''}, {patient.city or ''} {patient.postcode or ''}")
        console.print(f"Phone: {patient.phone or '-'}   Email: {patient.email or '-'}")
        console.print(f"Registered: {patient.registration_date}   Active: {'yes' if patient.is_active else 'no'}")
        history = self.app.patients.history(self.app.user, patient_id)
        columns = ["id", "date", "time", "service", "professional", "status", "outcome"]
        if self.app.user.can("records.view"):
            columns.append("notes")
        show_table("Appointment history", history, columns)

    def register(self):
        heading("Register patient")
        info("Use a synthetic NHS number in the 999 range, for example 9990000018.")
        patient = self.app.patients.register(
            self.app.user,
            nhs_number=ask("NHS number", required=True),
            first_name=ask("First name", required=True),
            last_name=ask("Last name", required=True),
            date_of_birth=ask_date("Date of birth"),
            address_line=ask("Address line"),
            city=ask("Town or city"),
            postcode=ask("Postcode"),
            phone=ask("Phone"),
            email=ask("Email"),
        )
        success(f"Registered {patient.full_name} with id {patient.id}.")

    def update_contact(self):
        patient_id = find_patient(self.app)
        if patient_id is None:
            return
        patient = self.app.patients.get(self.app.user, patient_id)
        info("Press Enter to keep the current value.")
        changes = {}
        for field, label in [("address_line", "Address line"), ("city", "Town or city"),
                             ("postcode", "Postcode"), ("phone", "Phone"), ("email", "Email")]:
            current = getattr(patient, field) or ""
            new_value = ask(label, current)
            if new_value != current:
                changes[field] = new_value
        if not changes:
            info("Nothing changed.")
            return
        self.app.patients.update_contact(self.app.user, patient_id, **changes)
        success("Contact details updated.")

    def deactivate(self):
        patient_id = find_patient(self.app)
        if patient_id is None or not confirm("Deactivate this patient and cancel future appointments?"):
            return
        cancelled = self.app.patients.deactivate(self.app.user, patient_id)
        success(f"Patient deactivated. {cancelled} future appointment(s) cancelled.")

    def reactivate(self):
        patient_id = ask_number("Patient id")
        self.app.patients.reactivate(self.app.user, patient_id)
        success("Patient reactivated.")

    def delete(self):
        patient_id = ask_number("Patient id")
        if confirm("Permanently delete this patient?"):
            self.app.patients.delete(self.app.user, patient_id)
            success("Patient deleted.")
