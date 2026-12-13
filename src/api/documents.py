from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..db import get_db
from .deps import get_document_or_404

router = APIRouter(tags=["documents"])


@router.delete("/documents/{document_id}", status_code=204)
def delete_document(document_id: int, db: Session = Depends(get_db)) -> None:
    document = get_document_or_404(db, document_id)
    storage_path = document.storage_path
    db.delete(document)
    db.commit()
    if storage_path:
        Path(storage_path).unlink(missing_ok=True)
