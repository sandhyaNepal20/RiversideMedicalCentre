import sys
from datetime import date, timedelta
from getpass import getpass

from rich.console import Console
from rich.prompt import Prompt
from rich.table import Table

from riverside.errors import RiversideError

console = Console()


def heading(title):
    console.print()
    console.rule(f"[bold cyan]{title}")


def success(message):
    console.print(f"[green]{message}")


def error(message):
    console.print(f"[red]Error:[/red] {message}")


def info(message):
    console.print(f"[dim]{message}")


def ask(label, default="", required=False):
    while True:
        value = Prompt.ask(label, default=default, show_default=bool(default), console=console).strip()
        if value or not required:
            return value
        error("This field is required.")


def ask_password(label="Password"):
    if sys.stdin.isatty():
        return getpass(f"{label}: ")
    return input(f"{label}: ")


def ask_number(label, default=None):
    while True:
        value = ask(label, "" if default is None else str(default))
        if value.isdigit():
            return int(value)
        error("Please enter a whole number.")


def ask_date(label, default=None):
    """Accepts YYYY-MM-DD, or the words today and tomorrow."""
    value = ask(f"{label} (YYYY-MM-DD)", default or "", required=True).lower()
    if value == "today":
        return date.today().isoformat()
    if value == "tomorrow":
        return (date.today() + timedelta(days=1)).isoformat()
    return value


def confirm(label):
    return ask(f"{label} (y/n)", "n").lower().startswith("y")


def choose(label, options):
    """Show numbered options and return the chosen value. Options are (text, value) pairs."""
    for number, (text, _) in enumerate(options, start=1):
        console.print(f"  {number}. {text}")
    while True:
        number = ask_number(label)
        if 1 <= number <= len(options):
            return options[number - 1][1]
        error("Not one of the options.")


def show_table(title, rows, columns=None):
    if not rows:
        info("No results.")
        return
    columns = columns or list(rows[0].keys())
    table = Table(title=title, header_style="bold")
    for column in columns:
        table.add_column(column.replace("_", " ").title())
    for row in rows:
        table.add_row(*["" if row.get(column) is None else str(row.get(column)) for column in columns])
    console.print(table)


def pause():
    Prompt.ask("[dim]Press Enter to continue", default="", show_default=False, console=console)


def run_menu(title, options):
    """Keep showing a menu until the user picks 0. Errors from the business layer are shown, not crashed on."""
    while True:
        heading(title)
        for number, (text, _) in enumerate(options, start=1):
            console.print(f"  {number}. {text}")
        console.print("  0. Back")
        choice = ask_number("Choose", 0)
        if choice == 0:
            return
        if not 1 <= choice <= len(options):
            error("Not one of the options.")
            continue
        try:
            options[choice - 1][1]()
        except RiversideError as problem:
            error(str(problem))
