import argparse

from riverside.business.auth_service import AuthService
from riverside.config import DATABASE_PATH, DATABASE_URL
from riverside.data_access import Database
from riverside.database.seed import DEMO_PASSWORDS, seed_database
from riverside.errors import RiversideError
from riverside.presentation.app import RiversideApp
from riverside.presentation.console import ask, ask_password, console, error, success


def fill_with_demo_data(database):
    console.print("[yellow]Creating a new database with synthetic demo data...")
    counts = seed_database(database)
    console.print(f"[yellow]Created {counts['patients']} patients and {counts['appointments']} appointments.")
    console.print(f"[yellow]Demo logins: admin / {DEMO_PASSWORDS['admin']}, "
                  f"reception1 / {DEMO_PASSWORDS['receptionist']}, "
                  f"clinician usernames from the admin user list / {DEMO_PASSWORDS['clinician']}")


def create_first_admin(database):
    """An empty database has no accounts, so the first admin is created here before anyone can log in."""
    console.print("[yellow]The database is empty. Create the first admin account to log in.")
    auth = AuthService(database)
    while True:
        username = ask("Admin username", "admin")
        password = ask_password("Admin password")
        if password != ask_password("Repeat password"):
            error("The passwords do not match.")
            continue
        try:
            auth.create_first_admin(username, password)
        except RiversideError as problem:
            error(str(problem))
            continue
        success("Admin account created. Log in, then add services, professionals, users and patients from the menus.")
        return


def prepare_database(reset, empty):
    if (reset or empty) and DATABASE_PATH.exists():
        DATABASE_PATH.unlink()
    is_new = not DATABASE_PATH.exists()
    database = Database(DATABASE_URL)
    database.create_tables()
    if is_new and not empty:
        fill_with_demo_data(database)
    elif not AuthService(database).has_users():
        create_first_admin(database)
    return database


def main():
    parser = argparse.ArgumentParser(description="Riverside Medical Centre administration system")
    parser.add_argument("--reset", action="store_true", help="delete the database and create fresh demo data")
    parser.add_argument("--empty", action="store_true",
                        help="delete the database and start with no data, only a new admin account")
    args = parser.parse_args()

    try:
        database = prepare_database(args.reset, args.empty)
    except (KeyboardInterrupt, EOFError):
        console.print("\nGoodbye.")
        return
    try:
        RiversideApp(database).run()
    except (KeyboardInterrupt, EOFError):
        console.print("\nGoodbye.")
    finally:
        database.close()


if __name__ == "__main__":
    main()
