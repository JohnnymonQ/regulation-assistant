import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.api import documents, search
from app.ingestion.embeddings import EmbeddingError

logger = logging.getLogger(__name__)

app = FastAPI(title="Regulation Assistant")
app.include_router(documents.router)
app.include_router(search.router)


class HealthResponse(BaseModel):
    status: str


@app.exception_handler(EmbeddingError)
def handle_embedding_error(request: Request, error: EmbeddingError) -> JSONResponse:
    logger.error("Embedding failed: %s", error)
    return JSONResponse(
        status_code=503, content={"detail": "The embedding service is unavailable"}
    )


@app.get("/health")
def health() -> HealthResponse:
    return HealthResponse(status="ok")
