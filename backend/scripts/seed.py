"""Idempotent initialization: run `python -m scripts.seed` from backend/."""

from app.config import Settings
from app.database import Database


def main() -> None:
    database = Database(Settings().database_path)
    database.initialize()
    with database.connection() as connection:
        employees = connection.execute("SELECT COUNT(*) FROM employees").fetchone()[0]
        documents = connection.execute("SELECT COUNT(*) FROM documents").fetchone()[0]
    print(f"Database ready: {employees} fictional employees, {documents} company documents.")


if __name__ == "__main__":
    main()
