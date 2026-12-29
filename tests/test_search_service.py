from datetime import date

from sqlalchemy.orm import Session

from app.db.models import EMBEDDING_DIMENSIONS, Chunk, Regulation
from app.retrieval.vector import search_chunks

TODAY = date(2026, 1, 15)


def make_vector(*values: float) -> list[float]:
    return list(values) + [0.0] * (EMBEDDING_DIMENSIONS - len(values))


class FakeEmbedder:
    def embed(self, texts: list[str]) -> list[list[float]]:
        return [make_vector(1.0) for _ in texts]


def store(session: Session, *chunks: Chunk) -> None:
    session.add(
        Regulation(
            title="Security and Privacy",
            number="45 CFR Part 164",
            source_url="https://example.org/part164.pdf",
            file_hash="a" * 64,
            chunks=list(chunks),
        )
    )
    session.commit()


def make_chunk(section: str, vector: list[float] | None, **dates: date) -> Chunk:
    return Chunk(section=section, text=section, page=1, embedding=vector, **dates)


def search(session: Session, limit: int = 5) -> list[str | None]:
    hits = search_chunks(session, FakeEmbedder(), "question", limit, TODAY)
    return [hit.chunk.section for hit in hits]


def test_closest_chunks_come_first_up_to_the_limit(session: Session) -> None:
    store(
        session,
        make_chunk("far", make_vector(0.0, 1.0)),
        make_chunk("near", make_vector(1.0)),
        make_chunk("middle", make_vector(1.0, 1.0)),
    )

    assert search(session, limit=2) == ["near", "middle"]


def test_score_is_cosine_similarity(session: Session) -> None:
    store(session, make_chunk("near", make_vector(1.0)))

    hit = search_chunks(session, FakeEmbedder(), "question", 1, TODAY)[0]

    assert hit.score == 1.0


def test_only_text_in_force_is_returned(session: Session) -> None:
    vector = make_vector(1.0)
    store(
        session,
        make_chunk("expired", vector, valid_to=date(2026, 1, 14)),
        make_chunk("future", vector, valid_from=date(2026, 1, 16)),
        make_chunk("last day", vector, valid_to=TODAY),
        make_chunk("undated", vector),
    )

    assert sorted(search(session)) == ["last day", "undated"]


def test_chunks_without_embedding_are_ignored(session: Session) -> None:
    store(session, make_chunk("pending", None))

    assert search(session) == []
