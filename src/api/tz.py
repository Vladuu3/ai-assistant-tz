from __future__ import annotations

import logging
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import TzDocument
from ..schemas import TzRead
from ..services.generator import build_gost_tz
from .deps import get_session_or_404, get_tz_or_404
from .serializers import tz_read

logger = logging.getLogger(__name__)

router = APIRouter(tags=["tz"])


@router.post("/sessions/{session_id}/generate", response_model=TzRead, status_code=201)
def generate_tz(session_id: int, db: Session = Depends(get_db)) -> TzRead:
    session = get_session_or_404(db, session_id)
    if session.structure is None:
        raise HTTPException(
            status_code=409,
            detail="Сначала сформируйте структуру AS-IS/TO-BE.",
        )

    next_version = max((item.version for item in session.tz_documents), default=0) + 1
    try:
        path, filename = build_gost_tz(session.project, session, next_version)
    except OSError as exc:  # pragma: no cover - depends on filesystem
        logger.exception("tz_generation_failed session_id=%d", session.id)
        raise HTTPException(
            status_code=500,
            detail=f"Не удалось сохранить документ ТЗ: {exc}",
        ) from exc

    tz = TzDocument(
        session_id=session.id,
        version=next_version,
        filename=filename,
        path=str(path),
    )
    db.add(tz)
    session.status = "generated"
    db.commit()
    db.refresh(tz)

    logger.info("tz_generated session_id=%d version=%d path=%s", session.id, next_version, path)
    return tz_read(tz)


@router.get("/sessions/{session_id}/tz", response_model=list[TzRead])
def list_session_tz(session_id: int, db: Session = Depends(get_db)) -> list[TzRead]:
    session = get_session_or_404(db, session_id)
    return [tz_read(tz) for tz in session.tz_documents]


@router.get("/tz/{tz_id}/download")
def download_tz(tz_id: int, db: Session = Depends(get_db)) -> FileResponse:
    tz = get_tz_or_404(db, tz_id)
    path = Path(tz.path)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Файл ТЗ не найден на диске.")
    return FileResponse(
        path,
        filename=tz.filename,
        media_type=(
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        ),
    )
