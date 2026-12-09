import unittest
from datetime import date

from riverside.database.models import Patient
from tests.base import DatabaseTestCase, PracticeTestCase


class PatientCrudTests(DatabaseTestCase):
    def test_patient_crud_through_repository(self):
        with self.database.unit_of_work() as uow:
            patient = uow.patients.add(Patient(nhs_number="9990000050", first_name="Carol", last_name="White",
                                               date_of_birth=date(1960, 4, 4), registration_date=date(2021, 3, 1)))
            patient_id = patient.id

        with self.database.unit_of_work() as uow:
            loaded = uow.patients.get(patient_id)
            self.assertEqual(loaded.full_name, "Carol White")
            uow.patients.update(loaded, phone="07700 900111")

        with self.database.unit_of_work() as uow:
            self.assertEqual(uow.patients.get(patient_id).phone, "07700 900111")
            uow.patients.delete(uow.patients.get(patient_id))

        with self.database.unit_of_work() as uow:
            self.assertIsNone(uow.patients.get(patient_id))


class RepositoryQueryTests(PracticeTestCase):
    def first_names(self, results):
        return [patient.first_name for patient in results]

    def test_search_matches_name_postcode_and_nhs_number(self):
        with self.database.unit_of_work() as uow:
            self.assertEqual(self.first_names(uow.patients.search("brow")), ["Alice"])
            self.assertEqual(self.first_names(uow.patients.search("TW1")), ["Alice"])
            self.assertEqual(self.first_names(uow.patients.search("999 000 0026")), ["Bob"])

    def test_search_hides_inactive_patients(self):
        with self.database.unit_of_work() as uow:
            uow.patients.update(uow.patients.get(self.ids["bob"]), is_active=False)
        with self.database.unit_of_work() as uow:
            self.assertEqual(uow.patients.search("Green"), [])
            self.assertEqual(len(uow.patients.search("Green", include_inactive=True)), 1)

    def test_search_text_is_treated_as_data_not_sql(self):
        with self.database.unit_of_work() as uow:
            self.assertEqual(uow.patients.search("' OR '1'='1"), [])
            self.assertEqual(len(uow.patients.list_all()), 2)

    def test_professional_service_lookup(self):
        with self.database.unit_of_work() as uow:
            self.assertTrue(uow.professionals.provides_service(self.ids["gp"], self.ids["consultation"]))
            self.assertFalse(uow.professionals.provides_service(self.ids["gp"], self.ids["vaccination"]))
            names = [p.last_name for p in uow.professionals.providing_service(self.ids["review"])]
            self.assertEqual(names, ["Hughes", "Okafor"])

    def test_audit_entries_are_saved(self):
        with self.database.unit_of_work() as uow:
            uow.audit.record("test", username="admin", table_name="patients", record_id=1)
        with self.database.unit_of_work() as uow:
            self.assertEqual(uow.audit.recent(1)[0].action, "test")


if __name__ == "__main__":
    unittest.main()
