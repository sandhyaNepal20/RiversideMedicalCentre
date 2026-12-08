"""Writes the CREATE TABLE and CREATE INDEX statements SQLite actually stored to evidence/schema.sql."""

from pathlib import Path

from sqlalchemy import text

from riverside.data_access import Database

ROOT = Path(__file__).resolve().parent.parent
CREATE_STARTS = ("CREATE TABLE ", "CREATE UNIQUE INDEX ", "CREATE INDEX ")


def add_if_not_exists(sql):
    """SQLite stores the statement without IF NOT EXISTS, so it is added back to make the file safe to run twice."""
    for start in CREATE_STARTS:
        if sql.startswith(start):
            return start + "IF NOT EXISTS " + sql[len(start):]
    return sql


def main():
    database = Database("sqlite:///:memory:")
    database.create_tables()
    with database.engine.connect() as connection:
        rows = connection.execute(text(
            "SELECT sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY type DESC, name"
        )).fetchall()
    statements = [add_if_not_exists(row[0]) for row in rows]
    output = ROOT / "evidence" / "schema.sql"
    output.parent.mkdir(exist_ok=True)
    output.write_text(";\n\n".join(statements) + ";\n", encoding="utf-8")
    print(f"Saved {len(statements)} statements to {output}")


if __name__ == "__main__":
    main()
