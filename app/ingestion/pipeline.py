import hashlib
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Chunk, Regulation
from app.ingestion.chunker import split_by_section
from app.ingestion.embeddings import Embedder
from app.ingestion.parser import extract_pages


@dataclass(frozen=True)
class RegulationMetadata:
    title: str
    number: str
    source_url: str
    published_on: date | None = None


@dataclass(frozen=True)
class IngestionResult:
    regulation: Regulation
    created: bool


def ingest_pdf(
    path: Path, metadata: RegulationMetadata, session: Session, embedder: Embedder
) -> IngestionResult:
    file_hash = hashlib.sha256(path.read_bytes()).hexdigest()
    existing = session.scalar(
        select(Regulation).where(Regulation.file_hash == file_hash)
    )
    if existing:
        return IngestionResult(existing, created=False)

    drafts = split_by_section(extract_pages(path))
    if not drafts:
        raise ValueError(f"{path.name} has no text to ingest")
    vectors = embedder.embed([draft.text for draft in drafts])

    regulation = Regulation(
        title=metadata.title,
        number=metadata.number,
        source_url=metadata.source_url,
        published_on=metadata.published_on,
        file_hash=file_hash,
        chunks=[
            Chunk(
                section=draft.section,
                text=draft.text,
                page=draft.page,
                embedding=vector,
            )
            for draft, vector in zip(drafts, vectors, strict=True)
        ],
    )
    session.add(regulation)
    session.commit()
    return IngestionResult(regulation, created=True)
