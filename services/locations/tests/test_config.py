"""The service must start with the settings docker-compose and .env.example give it."""

import pytest

from app.config import Settings

DSN = "dwms:secret@locations-db:5432/dwms"


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("DATABASE_URL", "LOCATIONS_DATABASE_URL", "DB_SCHEMA", "LOCATIONS_DB_SCHEMA"):
        monkeypatch.delenv(name, raising=False)


@pytest.mark.parametrize(
    "url",
    [f"postgresql+asyncpg://{DSN}", f"postgresql://{DSN}", f"postgres://{DSN}"],
)
def test_any_postgres_url_uses_the_psycopg_driver(
    monkeypatch: pytest.MonkeyPatch, url: str
) -> None:
    monkeypatch.setenv("DATABASE_URL", url)
    assert Settings(_env_file=None).database_url == f"postgresql+psycopg://{DSN}"


def test_env_example_names_are_accepted(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LOCATIONS_DATABASE_URL", f"postgresql+asyncpg://{DSN}")
    monkeypatch.setenv("LOCATIONS_DB_SCHEMA", "locations_v2")
    settings = Settings(_env_file=None)
    assert settings.database_url == f"postgresql+psycopg://{DSN}"
    assert settings.db_schema == "locations_v2"


def test_database_url_wins_over_the_service_specific_name(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://a@one/db")
    monkeypatch.setenv("LOCATIONS_DATABASE_URL", "postgresql+psycopg://b@two/db")
    assert Settings(_env_file=None).database_url == "postgresql+psycopg://a@one/db"
