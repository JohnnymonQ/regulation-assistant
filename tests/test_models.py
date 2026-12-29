from datetime import date

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from app.db.models import EMBEDDING_DIMENSIONS, Chunk, Regulation


def make_regulation(file_hash: str = "a" * 64) -> Regulation:
    return Regulation(
        title="Ley de Protección de Datos Personales",
        number="29733",
        source_url="https://example.org/29733.pdf",
        file_hash=file_hash,
    )


def make_vector(position: int) -> list[float]:
    vector = [0.0] * EMBEDDING_DIMENSIONS
    vector[position] = 1.0
    return vector


def test_models_and_migrations_are_in_sync(alembic_config: Config) -> None:
    command.check(alembic_config)


def test_migration_enables_vector_extension(session: Session) -> None:
    query = text("SELECT count(*) FROM pg_extension WHERE extname = 'vector'")

    assert session.scalar(query) == 1


def test_chunk_without_section_dates_or_embedding_is_stored(session: Session) -> None:
    regulation = make_regulation()
    regulation.chunks.append(Chunk(text="Preámbulo", page=1))

    session.add(regulation)
    session.commit()

    chunk = session.scalars(select(Chunk)).one()
    assert chunk.regulation.number == "29733"
    assert chunk.section is None
    assert chunk.valid_from is None
    assert chunk.valid_to is None
    assert chunk.embedding is None


def test_chunks_can_be_ordered_by_cosine_distance(session: Session) -> None:
    regulation = make_regulation()
    regulation.chunks.append(
        Chunk(section="164.502", text="far", page=1, embedding=make_vector(1))
    )
    regulation.chunks.append(
        Chunk(section="164.524", text="near", page=1, embedding=make_vector(0))
    )
    session.add(regulation)
    session.commit()

    query = select(Chunk).order_by(Chunk.embedding.cosine_distance(make_vector(0)))

    assert [chunk.text for chunk in session.scalars(query)] == ["near", "far"]


def test_embedding_with_wrong_dimension_is_rejected(session: Session) -> None:
    regulation = make_regulation()
    regulation.chunks.append(Chunk(text="short", page=1, embedding=[1.0, 2.0]))
    session.add(regulation)

    with pytest.raises(DBAPIError):
        session.commit()


def test_same_file_cannot_be_stored_twice(session: Session) -> None:
    session.add(make_regulation())
    session.commit()
    session.add(make_regulation())

    with pytest.raises(IntegrityError):
        session.commit()


@pytest.mark.parametrize(
    "invalid_fields",
    [
        {"page": 0},
        {"page": 1, "valid_from": date(2025, 3, 30), "valid_to": date(2025, 1, 1)},
    ],
)
def test_invalid_chunk_is_rejected(
    session: Session, invalid_fields: dict[str, object]
) -> None:
    regulation = make_regulation()
    regulation.chunks.append(Chunk(text="invalid", **invalid_fields))
    session.add(regulation)

    with pytest.raises(IntegrityError):
        session.commit()


def test_deleting_a_regulation_deletes_its_chunks(session: Session) -> None:
    regulation = make_regulation()
    regulation.chunks.append(Chunk(text="body", page=1))
    session.add(regulation)
    session.commit()

    session.delete(regulation)
    session.commit()

    assert session.scalar(select(func.count()).select_from(Chunk)) == 0
