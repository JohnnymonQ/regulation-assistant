from itertools import batched
from typing import Protocol

import httpx2

from app.core.settings import Settings
from app.db.models import EMBEDDING_DIMENSIONS


class EmbeddingError(Exception):
    pass


class Embedder(Protocol):
    def embed(self, texts: list[str]) -> list[list[float]]: ...


class OllamaEmbedder:
    def __init__(self, client: httpx2.Client, model: str, batch_size: int = 16) -> None:
        self.client = client
        self.model = model
        self.batch_size = batch_size

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [
            vector
            for batch in batched(texts, self.batch_size)
            for vector in self.embed_batch(list(batch))
        ]

    def embed_batch(self, texts: list[str]) -> list[list[float]]:
        payload = {"model": self.model, "input": texts, "truncate": False}
        try:
            response = self.client.post("/api/embed", json=payload)
            response.raise_for_status()
        except httpx2.HTTPStatusError as error:
            raise EmbeddingError(f"Ollama rejected: {error.response.text}") from error
        except httpx2.RequestError as error:
            raise EmbeddingError(f"Ollama is unreachable: {error}") from error
        vectors = response.json()["embeddings"]
        is_complete = len(vectors) == len(texts)
        if not is_complete or any(len(v) != EMBEDDING_DIMENSIONS for v in vectors):
            raise EmbeddingError("Ollama returned an unexpected number of values")
        return vectors


def create_embedder(settings: Settings) -> OllamaEmbedder:
    client = httpx2.Client(base_url=settings.ollama_url, timeout=120)
    return OllamaEmbedder(client, model=settings.embedding_model)
