from collections.abc import Iterator
from pathlib import Path

import pymupdf
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.dependencies import get_embedder
from app.db.models import EMBEDDING_DIMENSIONS
from app.db.session import get_session
from app.ingestion.embeddings import EmbeddingError
from app.main import app

FORM = {
    "title": "Security and Privacy",
    "number": "45 CFR Part 164",
    "source_url": "https://example.org/part164.pdf",
}


class FakeEmbedder:
    def embed(self, texts: list[str]) -> list[list[float]]:
        return [[1.0] + [0.0] * (EMBEDDING_DIMENSIONS - 1) for _ in texts]


class FailingEmbedder:
    def embed(self, texts: list[str]) -> list[list[float]]:
        raise EmbeddingError("Ollama is unreachable")


@pytest.fixture
def client(session: Session) -> Iterator[TestClient]:
    app.dependency_overrides[get_session] = lambda: session
    app.dependency_overrides[get_embedder] = FakeEmbedder
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def pdf_bytes(tmp_path: Path) -> bytes:
    with pymupdf.open() as document:
        page = document.new_page(width=612, height=792)
        page.insert_text((140, 300), "§ 164.104\nApplicability.\nA health plan.")
        return document.tobytes()


def upload(client: TestClient, content: bytes, form: dict[str, str] = FORM):
    files = {"file": ("part164.pdf", content, "application/pdf")}
    return client.post("/documents", data=form, files=files)


def test_uploading_a_pdf_creates_a_document(
    client: TestClient, pdf_bytes: bytes
) -> None:
    response = upload(client, pdf_bytes)

    assert response.status_code == 201
    assert response.json()["number"] == "45 CFR Part 164"
    assert response.json()["chunk_count"] == 1


def test_uploading_the_same_pdf_again_returns_the_existing_one(
    client: TestClient, pdf_bytes: bytes
) -> None:
    first = upload(client, pdf_bytes)

    second = upload(client, pdf_bytes)

    assert second.status_code == 200
    assert second.json() == first.json()


def test_uploading_a_file_that_is_not_a_pdf_is_rejected(client: TestClient) -> None:
    response = upload(client, b"plain text")

    assert response.status_code == 422
    assert response.json() == {"detail": "upload.pdf is not a PDF"}


def test_upload_without_a_valid_source_url_is_rejected(
    client: TestClient, pdf_bytes: bytes
) -> None:
    response = upload(client, pdf_bytes, {**FORM, "source_url": "not a url"})

    assert response.status_code == 422


def test_search_returns_citation_fields_and_a_disclaimer(
    client: TestClient, pdf_bytes: bytes
) -> None:
    document = upload(client, pdf_bytes).json()

    response = client.get("/search", params={"q": "who does it apply to?"})

    assert response.status_code == 200
    assert "not legal advice" in response.json()["disclaimer"]
    assert response.json()["results"] == [
        {
            "regulation_id": document["id"],
            "regulation_title": "Security and Privacy",
            "regulation_number": "45 CFR Part 164",
            "source_url": "https://example.org/part164.pdf",
            "section": "164.104",
            "page": 1,
            "text": "§ 164.104\nApplicability.\nA health plan.",
            "score": 1.0,
        }
    ]


@pytest.mark.parametrize(
    "params",
    [
        {},
        {"q": "   "},
        {"q": "x" * 1001},
        {"q": "a", "limit": 0},
        {"q": "a", "limit": 21},
    ],
)
def test_search_rejects_invalid_input(
    client: TestClient, params: dict[str, str | int]
) -> None:
    assert client.get("/search", params=params).status_code == 422


def test_search_reports_when_embeddings_are_unavailable(client: TestClient) -> None:
    app.dependency_overrides[get_embedder] = FailingEmbedder

    response = client.get("/search", params={"q": "anything"})

    assert response.status_code == 503
    assert response.json() == {"detail": "The embedding service is unavailable"}
