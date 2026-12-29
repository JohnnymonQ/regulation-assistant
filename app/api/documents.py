import shutil
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Annotated

from fastapi import APIRouter, Form, HTTPException, Response, UploadFile, status
from pydantic import BaseModel, Field, HttpUrl

from app.api.dependencies import EmbedderDependency, SessionDependency
from app.ingestion.pipeline import RegulationMetadata, ingest_pdf

router = APIRouter()


class DocumentForm(BaseModel):
    file: UploadFile
    title: str = Field(min_length=1)
    number: str = Field(min_length=1)
    source_url: HttpUrl
    published_on: date | None = None


class DocumentResponse(BaseModel):
    id: int
    title: str
    number: str
    source_url: str
    published_on: date | None
    chunk_count: int


@router.post("/documents", status_code=status.HTTP_201_CREATED)
def create_document(
    form: Annotated[DocumentForm, Form(media_type="multipart/form-data")],
    response: Response,
    session: SessionDependency,
    embedder: EmbedderDependency,
) -> DocumentResponse:
    metadata = RegulationMetadata(
        title=form.title,
        number=form.number,
        source_url=str(form.source_url),
        published_on=form.published_on,
    )
    with TemporaryDirectory() as directory:
        path = Path(directory) / "upload.pdf"
        with path.open("wb") as destination:
            shutil.copyfileobj(form.file.file, destination)
        try:
            result = ingest_pdf(path, metadata, session, embedder)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error

    if not result.created:
        response.status_code = status.HTTP_200_OK
    regulation = result.regulation
    return DocumentResponse(
        id=regulation.id,
        title=regulation.title,
        number=regulation.number,
        source_url=regulation.source_url,
        published_on=regulation.published_on,
        chunk_count=len(regulation.chunks),
    )
