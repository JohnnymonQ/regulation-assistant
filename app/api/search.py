from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel, StringConstraints

from app.api.dependencies import EmbedderDependency, SessionDependency
from app.retrieval.vector import SearchHit, search_chunks

DISCLAIMER = "Informational only, not legal advice."

router = APIRouter()

SearchQuery = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)
]


class SearchResult(BaseModel):
    regulation_id: int
    regulation_title: str
    regulation_number: str
    source_url: str
    section: str | None
    page: int
    text: str
    score: float


class SearchResponse(BaseModel):
    disclaimer: str
    results: list[SearchResult]


def to_result(hit: SearchHit) -> SearchResult:
    chunk = hit.chunk
    return SearchResult(
        regulation_id=chunk.regulation_id,
        regulation_title=chunk.regulation.title,
        regulation_number=chunk.regulation.number,
        source_url=chunk.regulation.source_url,
        section=chunk.section,
        page=chunk.page,
        text=chunk.text,
        score=hit.score,
    )


@router.get("/search")
def search(
    q: Annotated[SearchQuery, Query()],
    session: SessionDependency,
    embedder: EmbedderDependency,
    limit: Annotated[int, Query(ge=1, le=20)] = 5,
) -> SearchResponse:
    hits = search_chunks(session, embedder, q, limit, date.today())
    return SearchResponse(disclaimer=DISCLAIMER, results=[to_result(h) for h in hits])
