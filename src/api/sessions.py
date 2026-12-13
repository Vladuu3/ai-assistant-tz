from __future__ import annotations

import logging
import shutil

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..models import Message, Project
from ..models import Session as DialogueSession
from ..schemas import (
    ChatResponse,
    MessageCreate,
    MessageRead,
    SessionRead,
    SessionSummary,
    StructurePayload,
)
from ..services import dialogue, structuring
from .deps import get_project_or_404, get_session_or_404
from .serializers import session_read, session_summary

logger = logging.getLogger(__name__)

router = APIRouter(tags=["dialogue"])


def _latest_session(db: Session, project: Project) -> DialogueSession | None:
    return db.query(DialogueSession).filter(
        DialogueSession.project_id == project.id
    ).order_by(DialogueSession.id.desc()).first()


@router.post(
    "/projects/{project_id}/sessions",
    response_model=SessionRead,
    status_code=201,
)
def create_session(project_id: int, db: Session = Depends(get_db)) -> SessionRead:
    project = get_project_or_404(db, project_id)

    existing = _latest_session(db, project)
    if existing is not None and existing.status == "collecting":
        raise HTTPException(
            status_code=409,
            detail=(
                "У проекта уже есть незавершённый диалог. "
                f"Продолжите его (session_id={existing.id}) или создайте новый после завершения."
            ),
        )

    documents = list(project.documents)
    brief, messages, status = dialogue.create_session_data(project, documents)

    session = DialogueSession(project_id=project.id, status=status, brief=brief)
    db.add(session)
    db.flush()
    for message in messages:
        db.add(
            Message(
                session_id=session.id,
                role=message["role"],
                content=message["content"],
            )
        )
    db.commit()
    db.refresh(session)

    logger.info(
        "session_created session_id=%d project_id=%d status=%s messages=%d",
        session.id,
        project.id,
        status,
        len(messages),
    )
    return session_read(session)


@router.get("/projects/{project_id}/sessions", response_model=list[SessionSummary])
def list_project_sessions(project_id: int, db: Session = Depends(get_db)) -> list[SessionSummary]:
    project = get_project_or_404(db, project_id)
    sessions = (
        db.query(DialogueSession)
        .filter(DialogueSession.project_id == project.id)
        .order_by(DialogueSession.id.desc())
        .all()
    )
    return [session_summary(session) for session in sessions]


@router.get("/sessions/{session_id}", response_model=SessionRead)
def get_session(session_id: int, db: Session = Depends(get_db)) -> SessionRead:
    return session_read(get_session_or_404(db, session_id))


@router.delete("/sessions/{session_id}", status_code=204)
def delete_session(session_id: int, db: Session = Depends(get_db)) -> None:
    session = get_session_or_404(db, session_id)
    db.delete(session)
    db.commit()

    session_dir = get_settings().storage_dir / "tz" / f"session_{session_id}"
    shutil.rmtree(session_dir, ignore_errors=True)
    logger.info("session_deleted session_id=%d", session_id)


@router.post("/sessions/{session_id}/messages", response_model=ChatResponse)
def send_message(
    session_id: int,
    payload: MessageCreate,
    db: Session = Depends(get_db),
) -> ChatResponse:
    session = get_session_or_404(db, session_id)
    if session.status == "generated":
        raise HTTPException(
            status_code=409,
            detail="Диалог уже завершён, ТЗ сформировано. Создайте новый диалог.",
        )

    user_message = Message(session_id=session.id, role="user", content=payload.content.strip())
    db.add(user_message)
    db.flush()

    brief, answer, status = dialogue.handle_message(session.brief or {}, payload.content)
    session.brief = brief
    session.status = status

    assistant_message = Message(session_id=session.id, role="assistant", content=answer)
    db.add(assistant_message)
    db.commit()
    db.refresh(session)
    db.refresh(assistant_message)

    return ChatResponse(
        message=MessageRead.model_validate(assistant_message),
        session=session_read(session),
    )


@router.post("/sessions/{session_id}/structure", response_model=StructurePayload)
def build_structure(session_id: int, db: Session = Depends(get_db)) -> StructurePayload:
    session = get_session_or_404(db, session_id)
    if session.status == "generated":
        raise HTTPException(
            status_code=409,
            detail="ТЗ уже сформировано. Создайте новый диалог, чтобы изменить структуру.",
        )

    project = session.project
    structure = structuring.build_structure(db, project, session)
    session.structure = structure
    if session.status == "collecting":
        session.status = "ready"
    db.commit()
    db.refresh(session)
    return StructurePayload.model_validate(structure)


@router.patch("/sessions/{session_id}/structure", response_model=StructurePayload)
def update_structure(
    session_id: int,
    payload: StructurePayload,
    db: Session = Depends(get_db),
) -> StructurePayload:
    session = get_session_or_404(db, session_id)
    session.structure = payload.model_dump()
    if session.status == "collecting":
        session.status = "ready"
    db.commit()
    return payload
