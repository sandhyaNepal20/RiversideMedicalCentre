import calendar
import tkinter as tk
from datetime import date, timedelta
from tkinter import messagebox, ttk

from riverside.errors import RiversideError, ValidationError

main_window = None

BG = "#f2f5f8"
CARD = "#ffffff"
PRIMARY = "#1f3b57"
ACCENT = "#3d6f99"
TEXT = "#263238"
MUTED = "#64748b"
BORDER = "#d5dee8"


def configure_styles(root):
    """Give the whole app one consistent, modern ttk theme."""
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass
    style.configure(".", font=("Segoe UI", 10), background=BG, foreground=TEXT)
    style.configure("TFrame", background=BG)
    style.configure("Card.TFrame", background=CARD)
    style.configure("TLabel", background=BG, foreground=TEXT)
    style.configure("Muted.TLabel", background=BG, foreground=MUTED)
    style.configure("Card.TLabel", background=CARD, foreground=TEXT)
    style.configure("CardMuted.TLabel", background=CARD, foreground=MUTED)
    style.configure("CardTitle.TLabel", background=CARD, foreground=PRIMARY,
                    font=("Segoe UI", 20, "bold"))
    style.configure("Heading.TLabel", background=BG, foreground=PRIMARY,
                    font=("Segoe UI", 13, "bold"))
    style.configure("Warning.TLabel", background=CARD, foreground="#b3261e",
                    font=("Segoe UI", 9))
    style.configure("TButton", padding=(14, 7), font=("Segoe UI", 10))
    style.map("TButton", background=[("active", "#dbe7f0")],
              foreground=[("disabled", "#9aa5b1")])
    style.configure("Accent.TButton", background=ACCENT, foreground="white",
                    font=("Segoe UI", 10, "bold"), padding=(18, 8))
    style.map("Accent.TButton", background=[("active", "#356088"), ("pressed", "#2c5274")],
              foreground=[("disabled", "#b9c4c9")])
    style.configure("Nav.TButton", background=PRIMARY, foreground="white",
                    font=("Segoe UI", 10, "bold"), padding=(18, 8))
    style.map("Nav.TButton", background=[("active", "#2c5274"), ("pressed", "#25496b")],
              foreground=[("disabled", "#9aa5b1")])
    style.configure("Soft.TButton", background="#dbe7f0", foreground=PRIMARY,
                    font=("Segoe UI", 10, "bold"), padding=(12, 7))
    style.map("Soft.TButton", background=[("active", "#c8dcee"), ("pressed", "#bcd6ea")],
              foreground=[("disabled", "#9aa5b1")])
    style.configure("TEntry", padding=5)
    style.configure("TCombobox", padding=5)
    style.configure("TCheckbutton", background=BG)
    style.configure("Treeview", background=CARD, fieldbackground=CARD, rowheight=27,
                    font=("Segoe UI", 10), borderwidth=0)
    style.configure("Treeview.Heading", background=PRIMARY, foreground="white",
                    font=("Segoe UI", 10, "bold"), padding=(8, 7))
    style.map("Treeview", background=[("selected", "#cfe4f2")],
              foreground=[("selected", "#0f2c44")])
    style.configure("TSeparator", background=BORDER)
    style.configure("Vertical.TScrollbar", background="#dfe7ee", troughcolor=BG,
                    bordercolor=BG, arrowcolor=MUTED)
    style.configure("Horizontal.TScrollbar", background="#dfe7ee", troughcolor=BG,
                    bordercolor=BG, arrowcolor=MUTED)


def success(message):
    messagebox.showinfo("Done", message, parent=main_window)


def error(message):
    messagebox.showerror("Error", message, parent=main_window)


def info(message):
    messagebox.showinfo("Information", message, parent=main_window)


def place_over_main(window, width=None, height=None):
    """Centre a popup window over the main window instead of the top left of the screen."""
    window.update_idletasks()
    owner = main_window or window.master.winfo_toplevel()
    width = width or window.winfo_reqwidth()
    height = height or window.winfo_reqheight()
    x = owner.winfo_rootx() + (owner.winfo_width() - width) // 2
    y = owner.winfo_rooty() + (owner.winfo_height() - height) // 3
    window.geometry(f"{width}x{height}+{max(x, 0)}+{max(y, 0)}")


def safely(action):
    """Wrap a button action so problems from the business layer show in a message box."""

    def run(*_):
        try:
            action()
        except RiversideError as problem:
            error(str(problem))

    return run


def whole_number(text, label):
    text = str(text).strip()
    if not text.isdigit():
        raise ValidationError(f"{label} must be a whole number.")
    return int(text)


def to_date(text):
    """Accepts YYYY-MM-DD, or the words today and tomorrow."""
    text = text.strip().lower()
    if text == "today":
        return date.today().isoformat()
    if text == "tomorrow":
        return (date.today() + timedelta(days=1)).isoformat()
    return text


class CalendarPopup(tk.Toplevel):
    """A small month calendar. Clicking a day writes it into the given StringVar."""

    def __init__(self, anchor, variable):
        super().__init__(anchor)
        self.variable = variable
        self.title("Pick a date")
        self.resizable(False, False)
        self.configure(background=BG)
        self.transient(anchor.winfo_toplevel())
        try:
            self.chosen = date.fromisoformat(to_date(variable.get()))
        except ValueError:
            self.chosen = date.today()
        self.year = self.chosen.year
        self.month = self.chosen.month

        header = ttk.Frame(self, padding=(8, 8, 8, 0))
        header.pack(fill="x")
        ttk.Button(header, text="<<", width=3, command=lambda: self.move(-12)).pack(side="left")
        ttk.Button(header, text="<", width=3, command=lambda: self.move(-1)).pack(side="left")
        ttk.Button(header, text=">>", width=3, command=lambda: self.move(12)).pack(side="right")
        ttk.Button(header, text=">", width=3, command=lambda: self.move(1)).pack(side="right")
        self.month_label = ttk.Label(header, text="", anchor="center", font=("Segoe UI", 10, "bold"))
        self.month_label.pack(side="left", fill="x", expand=True)

        self.days = tk.Frame(self, padx=8, pady=6, bg=BG)
        self.days.pack()
        footer = ttk.Frame(self, padding=(8, 0, 8, 8))
        footer.pack(fill="x")
        ttk.Button(footer, text="Today", command=lambda: self.pick(date.today())).pack(side="left")
        ttk.Button(footer, text="Close", command=self.destroy).pack(side="right")
        self.bind("<Escape>", lambda _: self.destroy())
        self.draw()

        self.update_idletasks()
        x = anchor.winfo_rootx()
        y = anchor.winfo_rooty() + anchor.winfo_height() + 2
        self.geometry(f"+{x}+{y}")
        self.grab_set()
        self.focus_set()

    def move(self, months):
        total = self.year * 12 + self.month - 1 + months
        self.year, self.month = divmod(total, 12)
        self.month += 1
        self.draw()

    def draw(self):
        for widget in self.days.winfo_children():
            widget.destroy()
        self.month_label.configure(text=f"{calendar.month_name[self.month]} {self.year}")
        for column, name in enumerate(["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]):
            tk.Label(self.days, text=name, width=4, fg="#8496a8", bg=BG,
                     font=("Segoe UI", 8, "bold")).grid(row=0, column=column)
        today = date.today()
        for row, week in enumerate(calendar.Calendar().monthdatescalendar(self.year, self.month), start=1):
            for column, day in enumerate(week):
                colour = CARD
                if day == self.chosen:
                    colour = PRIMARY
                elif day == today:
                    colour = "#dcebf5"
                button = tk.Button(self.days, text=day.day, width=4, relief="flat", bd=0, bg=colour,
                                   fg="white" if day == self.chosen else (TEXT if day.month == self.month else "#b6c2cc"),
                                   activebackground=ACCENT, activeforeground="white", cursor="hand2",
                                   command=lambda chosen=day: self.pick(chosen))
                button.grid(row=row, column=column, padx=1, pady=1)

    def pick(self, chosen):
        self.variable.set(chosen.isoformat())
        self.destroy()


class DatePicker(ttk.Frame):
    """A date box with a button that opens a calendar. Typing a date still works."""

    def __init__(self, parent, variable, width=14):
        super().__init__(parent)
        self.variable = variable
        self.entry = ttk.Entry(self, textvariable=variable, width=width)
        self.entry.pack(side="left")
        self.button = ttk.Button(self, text="\U0001F4C5", width=3, command=self.open_calendar)
        self.button.pack(side="left", padx=(2, 0))

    def open_calendar(self):
        CalendarPopup(self.entry, self.variable)


class Field:
    """One input on a form. kind is text, password, date, phone, choice or check."""

    def __init__(self, name, label, default="", kind="text", options=None, required=False):
        self.name = name
        self.label = label
        self.default = default
        self.kind = kind
        self.options = options or []
        self.required = required
        self.variable = None

    def build(self, parent):
        if self.kind == "check":
            self.variable = tk.BooleanVar(value=bool(self.default))
            return ttk.Checkbutton(parent, variable=self.variable)
        if self.kind == "choice":
            texts = [text for text, _ in self.options]
            start = texts[0] if texts else ""
            for text, value in self.options:
                if value == self.default:
                    start = text
            self.variable = tk.StringVar(value=start)
            return ttk.Combobox(parent, textvariable=self.variable, values=texts, state="readonly", width=45)
        if self.kind == "date":
            self.variable = tk.StringVar(value=to_date(str(self.default or "")))
            return DatePicker(parent, self.variable)
        self.variable = tk.StringVar(value="" if self.default is None else str(self.default))
        if self.kind == "phone":
            only_digits = parent.register(lambda text: all(c.isdigit() or c == " " for c in text) and len(text) <= 13)
            return ttk.Entry(parent, textvariable=self.variable, width=48, validate="key",
                             validatecommand=(only_digits, "%P"))
        return ttk.Entry(parent, textvariable=self.variable, width=48, show="*" if self.kind == "password" else "")

    def read(self):
        if self.kind == "check":
            return self.variable.get()
        if self.kind == "choice":
            for text, value in self.options:
                if text == self.variable.get():
                    return value
            return None
        if self.kind == "password":
            return self.variable.get()
        return self.variable.get().strip()


class FormDialog(tk.Toplevel):
    """A small window with labelled inputs. values stays None if the user cancels."""

    def __init__(self, parent, title, fields, note=""):
        super().__init__(parent)
        self.title(title)
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())
        self.configure(background=BG)
        self.fields = fields
        self.values = None

        body = ttk.Frame(self, padding=14)
        body.pack(fill="both", expand=True)
        row = 0
        if note:
            ttk.Label(body, text=note, wraplength=460, justify="left",
                      style="Muted.TLabel").grid(
                row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))
            row = 1
        first_input = None
        for field in fields:
            label = field.label + (" *" if field.required else "")
            ttk.Label(body, text=label).grid(row=row, column=0, sticky="w", padx=(0, 10), pady=3)
            widget = field.build(body)
            widget.grid(row=row, column=1, sticky="w", pady=3)
            if first_input is None and field.kind != "check":
                first_input = widget
            row += 1

        buttons = ttk.Frame(body)
        buttons.grid(row=row, column=0, columnspan=2, sticky="e", pady=(12, 0))
        ttk.Button(buttons, text="OK", style="Accent.TButton", command=self.ok).pack(side="left", padx=4)
        ttk.Button(buttons, text="Cancel", command=self.destroy).pack(side="left")
        self.bind("<Return>", lambda _: self.ok())
        self.bind("<Escape>", lambda _: self.destroy())
        place_over_main(self)
        if first_input is not None:
            first_input.focus_set()

    def ok(self):
        values = {}
        for field in self.fields:
            value = field.read()
            if field.required and value in ("", None):
                error(f"{field.label} is required.")
                return
            values[field.name] = value
        self.values = values
        self.destroy()


def ask_form(parent, title, fields, note=""):
    """Show a form and wait for it. Returns a dict of values, or None if cancelled."""
    dialog = FormDialog(parent, title, fields, note)
    dialog.grab_set()
    parent.wait_window(dialog)
    return dialog.values


def confirm(question):
    return messagebox.askyesno("Please confirm", question, parent=main_window)


class DataTable(ttk.Frame):
    """A scrolling table that shows a list of dicts."""

    def __init__(self, parent, height=18):
        super().__init__(parent)
        self.columns = []
        self.rows = []
        self.open_action = None
        self.menu_actions = []
        self.tree = ttk.Treeview(self, show="headings", height=height, selectmode="browse")
        self.tree.bind("<Double-1>", self.double_clicked)
        self.tree.bind("<Button-3>", self.right_clicked)
        down = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        across = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=down.set, xscrollcommand=across.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        down.grid(row=0, column=1, sticky="ns")
        across.grid(row=1, column=0, sticky="ew")
        self.tree.tag_configure("even", background="#f8fafc")
        self.tree.tag_configure("odd", background=CARD)
        self.count = ttk.Label(self, text="", style="Muted.TLabel")
        self.count.grid(row=2, column=0, sticky="w", pady=(4, 0))
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)

    def show(self, rows, columns=None, open_action=None, menu_actions=()):
        """Fill the table. open_action runs on double-click, menu_actions appear on right-click."""
        self.tree.delete(*self.tree.get_children())
        self.rows = rows
        self.open_action = open_action
        self.menu_actions = list(menu_actions)
        self.columns = columns or (list(rows[0].keys()) if rows else [])
        self.tree.configure(columns=self.columns)
        for column in self.columns:
            cells = [str(row.get(column) or "") for row in rows[:200]]
            longest = max([len(column)] + [len(cell) for cell in cells])
            self.tree.heading(column, text=column.replace("_", " ").title())
            self.tree.column(column, width=min(320, max(60, longest * 8)), anchor="w")
        for number, row in enumerate(rows):
            values = ["" if row.get(column) is None else str(row.get(column)) for column in self.columns]
            tag = "even" if number % 2 == 0 else "odd"
            self.tree.insert("", "end", iid=str(number), values=values, tags=(tag,))
        hint = ""
        if rows and open_action:
            hint = "   Double-click a row to open it."
        if rows and self.menu_actions:
            hint += "   Right-click a row for more actions."
        self.count.configure(text=(f"{len(rows)} row(s)" + hint) if rows else "No results.")

    def selected_row(self):
        """The full dict behind the selected row, including columns that are not shown."""
        selection = self.tree.selection()
        if not selection:
            return {}
        return self.rows[int(selection[0])]

    def selected(self, column):
        """Value of a column in the selected row, or an empty string."""
        value = self.selected_row().get(column)
        return "" if value is None else str(value)

    def double_clicked(self, event):
        if self.tree.identify_row(event.y) and self.open_action:
            self.open_action()

    def right_clicked(self, event):
        row = self.tree.identify_row(event.y)
        if not row or not self.menu_actions:
            return
        self.tree.selection_set(row)
        menu = tk.Menu(self, tearoff=False)
        for text, action in self.menu_actions:
            if text == "-":
                menu.add_separator()
            else:
                menu.add_command(label=text, command=action)
        menu.tk_popup(event.x_root, event.y_root)


def show_window(parent, title, rows, columns=None, text=""):
    """Open a separate window with some text above a table."""
    window = tk.Toplevel(parent)
    window.title(title)
    window.transient(main_window or parent.winfo_toplevel())
    window.configure(background=BG)
    place_over_main(window, 900, 520)
    frame = ttk.Frame(window, padding=10)
    frame.pack(fill="both", expand=True)
    if text:
        ttk.Label(frame, text=text, justify="left").pack(anchor="w", pady=(0, 8))
    table = DataTable(frame)
    table.pack(fill="both", expand=True)
    table.show(rows, columns)
    return window


class Page(ttk.Frame):
    """A notebook tab: rows of buttons, a title, then a results table."""

    buttons_per_row = 5

    def __init__(self, parent, app):
        super().__init__(parent, padding=(16, 12))
        self.app = app
        self.button_count = 0
        self.top = ttk.Frame(self)
        self.top.pack(fill="x")
        self.button_area = ttk.Frame(self)
        self.button_area.pack(fill="x", pady=(4, 6))
        self.heading = ttk.Label(self, text="", style="Heading.TLabel")
        self.heading.pack(anchor="w", pady=(2, 0))
        ttk.Separator(self).pack(fill="x", pady=(6, 8))
        self.table = DataTable(self)
        self.table.pack(fill="both", expand=True)

    @property
    def user(self):
        return self.app.user

    def add_button(self, text, action):
        row, column = divmod(self.button_count, self.buttons_per_row)
        button = ttk.Button(self.button_area, text=text, style="Soft.TButton", command=safely(action))
        button.grid(row=row, column=column, sticky="ew", padx=2, pady=2)
        self.button_area.columnconfigure(column, weight=1, uniform="buttons")
        self.button_count += 1

    def show_rows(self, title, rows, columns=None, open_action=None, menu_actions=()):
        self.heading.configure(text=title)
        if open_action:
            open_action = safely(open_action)
        menu_actions = [(text, action if text == "-" else safely(action)) for text, action in menu_actions]
        self.table.show(rows, columns, open_action, menu_actions)

    def selected_id(self, column="id"):
        """The id in the selected row as a number."""
        return whole_number(self.table.selected(column), "Selected row id")

    def ask(self, title, fields, note=""):
        return ask_form(self, title, fields, note)
