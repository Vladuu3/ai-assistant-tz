from __future__ import annotations

from fastapi import HTTPException
from sqlalchemy.orm import Session

from ..models import Document, Project, TzDocument
from ..models import Session as DialogueSession


def get_project_or_404(db: Session, project_id: int) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Проект не найден.")
    return project


def get_session_or_404(db: Session, session_id: int) -> DialogueSession:
    session = db.get(DialogueSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Диалог не найден.")
    return session


def get_document_or_404(db: Session, document_id: int) -> Document:
    document = db.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Документ не найден.")
    return document


def get_tz_or_404(db: Session, tz_id: int) -> TzDocument:
    tz = db.get(TzDocument, tz_id)
    if tz is None:
        raise HTTPException(status_code=404, detail="ТЗ не найдено.")
    return tz
