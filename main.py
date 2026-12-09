import argparse

from riverside.config import DATABASE_PATH, DATABASE_URL
from riverside.data_access import Database
from riverside.database.seed import DEMO_PASSWORDS, seed_database
from riverside.presentation.app import RiversideApp


def fill_with_demo_data(database):
    """Seed a new database and return the demo login text shown on the login screen."""
    print("Creating a new database with synthetic demo data...")
    counts = seed_database(database)
    print(f"Created {counts['patients']} patients and {counts['appointments']} appointments.")
    return (f"Demo logins: admin / {DEMO_PASSWORDS['admin']},  reception1 / {DEMO_PASSWORDS['receptionist']}\n"
            f"Clinicians: usernames from the admin user list / {DEMO_PASSWORDS['clinician']}")


def prepare_database(reset, empty):
    if (reset or empty) and DATABASE_PATH.exists():
        DATABASE_PATH.unlink()
    is_new = not DATABASE_PATH.exists()
    database = Database(DATABASE_URL)
    database.create_tables()
    login_hint = ""
    if is_new and not empty:
        login_hint = fill_with_demo_data(database)
    return database, login_hint


def main():
    parser = argparse.ArgumentParser(description="Riverside Medical Centre administration system")
    parser.add_argument("--reset", action="store_true", help="delete the database and create fresh demo data")
    parser.add_argument("--empty", action="store_true",
                        help="delete the database and start with no data, only a new admin account")
    args = parser.parse_args()

    database, login_hint = prepare_database(args.reset, args.empty)
    try:
        RiversideApp(database, login_hint).run()
    finally:
        database.close()


if __name__ == "__main__":
    main()
