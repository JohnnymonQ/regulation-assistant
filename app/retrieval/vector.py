from dataclasses import dataclass
from datetime import date

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload

from app.db.models import Chunk
from app.ingestion.embeddings import Embedder


@dataclass(frozen=True)
class SearchHit:
    chunk: Chunk
    score: float


def search_chunks(
    session: Session, embedder: Embedder, query: str, limit: int, on_date: date
) -> list[SearchHit]:
    vector = embedder.embed([query])[0]
    distance = Chunk.embedding.cosine_distance(vector)
    statement = (
        select(Chunk, distance)
        .options(joinedload(Chunk.regulation))
        .where(
            Chunk.embedding.is_not(None),
            or_(Chunk.valid_from.is_(None), Chunk.valid_from <= on_date),
            or_(Chunk.valid_to.is_(None), Chunk.valid_to >= on_date),
        )
        .order_by(distance, Chunk.id)
        .limit(limit)
    )
    return [
        SearchHit(chunk, score=1 - chunk_distance)
        for chunk, chunk_distance in session.execute(statement)
    ]
