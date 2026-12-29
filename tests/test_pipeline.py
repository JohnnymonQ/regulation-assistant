from pathlib import Path

import pymupdf
import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import EMBEDDING_DIMENSIONS, Chunk, Regulation
from app.ingestion.embeddings import EmbeddingError
from app.ingestion.pipeline import RegulationMetadata, ingest_pdf

METADATA = RegulationMetadata(
    title="Security and Privacy",
    number="45 CFR Part 164",
    source_url="https://example.org/part164.pdf",
)


class FakeEmbedder:
    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def embed(self, texts: list[str]) -> list[list[float]]:
        self.calls.append(texts)
        return [[1.0] + [0.0] * (EMBEDDING_DIMENSIONS - 1) for _ in texts]


class FailingEmbedder:
    def embed(self, texts: list[str]) -> list[list[float]]:
        raise EmbeddingError("unavailable")


def make_pdf(path: Path, text: str) -> Path:
    with pymupdf.open() as document:
        page = document.new_page(width=612, height=792)
        if text:
            page.insert_text((140, 300), text)
        document.save(path)
    return path


@pytest.fixture
def pdf(tmp_path: Path) -> Path:
    text = "§ 164.104\nApplicability.\nThis part applies to a health plan."
    return make_pdf(tmp_path / "part164.pdf", text)


def count(session: Session, model: type[Regulation | Chunk]) -> int:
    return session.scalar(select(func.count()).select_from(model))


def test_chunks_are_stored_with_their_embeddings(session: Session, pdf: Path) -> None:
    embedder = FakeEmbedder()

    result = ingest_pdf(pdf, METADATA, session, embedder)

    chunk = session.scalars(select(Chunk)).one()
    assert result.created
    assert result.regulation.number == "45 CFR Part 164"
    assert chunk.section == "164.104"
    assert chunk.page == 1
    assert chunk.embedding is not None
    assert embedder.calls == [[chunk.text]]


def test_same_file_is_not_ingested_twice(session: Session, pdf: Path) -> None:
    first = ingest_pdf(pdf, METADATA, session, FakeEmbedder())
    embedder = FakeEmbedder()

    second = ingest_pdf(pdf, METADATA, session, embedder)

    assert not second.created
    assert second.regulation.id == first.regulation.id
    assert embedder.calls == []
    assert count(session, Regulation) == 1
    assert count(session, Chunk) == 1


def test_nothing_is_stored_when_embedding_fails(session: Session, pdf: Path) -> None:
    with pytest.raises(EmbeddingError):
        ingest_pdf(pdf, METADATA, session, FailingEmbedder())

    assert count(session, Regulation) == 0


def test_pdf_without_text_is_rejected(session: Session, tmp_path: Path) -> None:
    path = make_pdf(tmp_path / "blank.pdf", "")

    with pytest.raises(ValueError, match="no text"):
        ingest_pdf(path, METADATA, session, FakeEmbedder())
