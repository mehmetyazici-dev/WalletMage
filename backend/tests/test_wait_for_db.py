from app.db import wait_for_db


class FakeConnection:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return None

    def execute(self, statement):
        return None


class FakeEngine:
    def connect(self):
        return FakeConnection()


def test_wait_for_database_checks_connection(monkeypatch) -> None:
    created_urls = []

    def fake_create_engine(database_url, pool_pre_ping):
        created_urls.append(database_url)
        return FakeEngine()

    monkeypatch.setattr(wait_for_db, "create_engine", fake_create_engine)

    wait_for_db.wait_for_database("postgresql+psycopg://user:pass@db:5432/app")

    assert created_urls == ["postgresql+psycopg://user:pass@db:5432/app"]
