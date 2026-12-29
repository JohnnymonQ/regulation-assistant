from functools import lru_cache
from typing import Annotated

from fastapi import Depends
from sqlalchemy.orm import Session

from app.core.settings import Settings
from app.db.session import get_session
from app.ingestion.embeddings import Embedder, create_embedder


@lru_cache
def get_embedder() -> Embedder:
    return create_embedder(Settings())


SessionDependency = Annotated[Session, Depends(get_session)]
EmbedderDependency = Annotated[Embedder, Depends(get_embedder)]
