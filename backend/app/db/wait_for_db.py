import time

from sqlalchemy import create_engine, text
from sqlalchemy.exc import OperationalError

from app.core.config import settings


def wait_for_database(
    database_url: str,
    attempts: int = 30,
    delay_seconds: float = 2.0,
) -> None:
    engine = create_engine(database_url, pool_pre_ping=True)
    last_error: OperationalError | None = None

    for attempt in range(1, attempts + 1):
        try:
            with engine.connect() as connection:
                connection.execute(text("SELECT 1"))
            return
        except OperationalError as error:
            last_error = error
            print(f"Database is not ready yet ({attempt}/{attempts}). Retrying...")
            time.sleep(delay_seconds)

    raise RuntimeError("Database did not become ready in time.") from last_error


if __name__ == "__main__":
    wait_for_database(settings.database_url)
