import pytest

from app.core.settings import Settings


def test_database_url_is_built_from_environment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("POSTGRES_USER", "alice")
    monkeypatch.setenv("POSTGRES_PASSWORD", "p@ss/word")
    monkeypatch.setenv("POSTGRES_DB", "laws")
    monkeypatch.setenv("POSTGRES_HOST", "db")
    monkeypatch.setenv("POSTGRES_PORT", "5432")

    url = Settings(_env_file=None).database_url

    assert url.drivername == "postgresql+psycopg"
    assert url.username == "alice"
    assert url.password == "p@ss/word"
    assert url.host == "db"
    assert url.port == 5432
    assert url.database == "laws"


def test_password_is_not_exposed_in_repr(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("POSTGRES_USER", "alice")
    monkeypatch.setenv("POSTGRES_PASSWORD", "top-secret")
    monkeypatch.setenv("POSTGRES_DB", "laws")

    assert "top-secret" not in repr(Settings(_env_file=None))
