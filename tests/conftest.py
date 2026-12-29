from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session

from app.core.settings import Settings

ALEMBIC_INI = Path(__file__).parents[1] / "alembic.ini"


def create_database_if_missing(settings: Settings, name: str) -> None:
    engine = create_engine(settings.database_url, isolation_level="AUTOCOMMIT")
    with engine.connect() as connection:
        exists = connection.scalar(
            text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": name}
        )
        if not exists:
            connection.execute(text(f'CREATE DATABASE "{name}"'))
    engine.dispose()


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    settings = Settings()
    name = f"{settings.postgres_db}_test"
    create_database_if_missing(settings, name)
    test_engine = create_engine(settings.database_url.set(database=name))
    config = Config(ALEMBIC_INI)
    with test_engine.begin() as connection:
        config.attributes["connection"] = connection
        command.downgrade(config, "base")
        command.upgrade(config, "head")
    yield test_engine
    test_engine.dispose()


@pytest.fixture
def alembic_config(engine: Engine) -> Iterator[Config]:
    config = Config(ALEMBIC_INI)
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        yield config


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    with engine.connect() as connection:
        transaction = connection.begin()
        with Session(
            bind=connection, join_transaction_mode="create_savepoint"
        ) as test_session:
            yield test_session
        transaction.rollback()
