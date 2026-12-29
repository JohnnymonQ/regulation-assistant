from alembic import context
from sqlalchemy import Connection

from app.db.models import Base
from app.db.session import get_engine


def run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connection = context.config.attributes.get("connection")
    if connection is not None:
        run_migrations(connection)
        return
    with get_engine().connect() as new_connection:
        run_migrations(new_connection)


run_migrations_online()
