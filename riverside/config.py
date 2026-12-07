import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATABASE_PATH = Path(os.environ.get("RIVERSIDE_DB", PROJECT_ROOT / "riverside.db"))
DATABASE_URL = f"sqlite:///{DATABASE_PATH.as_posix()}"

MAX_FAILED_LOGINS = 5
LOCKOUT_MINUTES = 15
MIN_PASSWORD_LENGTH = 8
SLOT_MINUTES = 15
