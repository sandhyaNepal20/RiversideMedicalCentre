from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from riverside.config import DATABASE_URL
from riverside.data_access.unit_of_work import UnitOfWork
from riverside.database.indexes import add_indexes
from riverside.database.models import Base


def turn_on_sqlite_settings(dbapi_connection, connection_record):
    """SQLite ignores foreign keys unless this pragma is set on every new connection."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys = ON")
    cursor.execute("PRAGMA journal_mode = WAL")
    cursor.close()


class Database:
    """Owns the SQLite engine and creates units of work for the business layer."""

    def __init__(self, url=DATABASE_URL, echo=False):
        self.url = url
        self.engine = create_engine(url, echo=echo)
        event.listen(self.engine, "connect", turn_on_sqlite_settings)
        self.make_session = sessionmaker(self.engine, expire_on_commit=False)

    def create_tables(self):
        Base.metadata.create_all(self.engine)
        add_indexes(self.engine)

    def drop_tables(self):
        Base.metadata.drop_all(self.engine)

    def unit_of_work(self):
        return UnitOfWork(self.make_session)

    def close(self):
        self.engine.dispose()
