import json

import httpx2
import pytest

from app.db.models import EMBEDDING_DIMENSIONS
from app.ingestion.embeddings import EmbeddingError, OllamaEmbedder

VECTOR = [1.0] + [0.0] * (EMBEDDING_DIMENSIONS - 1)


def make_embedder(
    handler: httpx2.MockTransport, batch_size: int = 16
) -> OllamaEmbedder:
    client = httpx2.Client(transport=handler, base_url="http://ollama.test")
    return OllamaEmbedder(client, model="bge-m3", batch_size=batch_size)


def test_texts_are_sent_in_batches_without_truncation() -> None:
    requests: list[dict[str, object]] = []

    def handle(request: httpx2.Request) -> httpx2.Response:
        assert request.url.path == "/api/embed"
        body = json.loads(request.content)
        requests.append(body)
        return httpx2.Response(200, json={"embeddings": [VECTOR] * len(body["input"])})

    embedder = make_embedder(httpx2.MockTransport(handle), batch_size=2)

    vectors = embedder.embed(["a", "b", "c"])

    assert vectors == [VECTOR] * 3
    assert [request["input"] for request in requests] == [["a", "b"], ["c"]]
    assert all(request["truncate"] is False for request in requests)
    assert all(request["model"] == "bge-m3" for request in requests)


@pytest.mark.parametrize(
    "response",
    [
        httpx2.Response(404, json={"error": "model not found"}),
        httpx2.Response(200, json={"embeddings": []}),
        httpx2.Response(200, json={"embeddings": [[1.0, 2.0]]}),
    ],
)
def test_unusable_response_raises_embedding_error(response: httpx2.Response) -> None:
    embedder = make_embedder(httpx2.MockTransport(lambda request: response))

    with pytest.raises(EmbeddingError):
        embedder.embed(["a"])


def test_unreachable_server_raises_embedding_error() -> None:
    def handle(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("refused", request=request)

    embedder = make_embedder(httpx2.MockTransport(handle))

    with pytest.raises(EmbeddingError, match="Ollama"):
        embedder.embed(["a"])
