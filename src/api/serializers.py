from __future__ import annotations

from ..models import Document, Project, TzDocument
from ..models import Session as DialogueSession
from ..schemas import (
    DocumentRead,
    MessageRead,
    ProjectDetail,
    ProjectRead,
    SessionRead,
    SessionSummary,
    StructurePayload,
    TzRead,
)
from ..services import dialogue


def project_read(project: Project) -> ProjectRead:
    return ProjectRead(
        id=project.id,
        name=project.name,
        description=project.description,
        customer=project.customer,
        document_count=project.document_count,
        session_count=project.session_count,
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


def document_read(document: Document) -> DocumentRead:
    return DocumentRead(
        id=document.id,
        project_id=document.project_id,
        filename=document.filename,
        content_type=document.content_type,
        size=document.size,
        char_count=document.char_count,
        pages=document.pages,
        warnings=document.warnings,
        created_at=document.created_at,
    )


def message_read(message: object) -> MessageRead:
    return MessageRead.model_validate(message)


def session_summary(session: DialogueSession) -> SessionSummary:
    brief = session.brief or {}
    return SessionSummary(
        id=session.id,
        project_id=session.project_id,
        status=session.status,  # type: ignore[arg-type]
        progress=dialogue.progress(brief),
        current_question=dialogue.current_question(brief),
        created_at=session.created_at,
        updated_at=session.updated_at,
    )


def tz_read(tz: TzDocument) -> TzRead:
    return TzRead(
        id=tz.id,
        session_id=tz.session_id,
        version=tz.version,
        filename=tz.filename,
        download_url=f"/api/v1/tz/{tz.id}/download",
        created_at=tz.created_at,
    )


def session_read(session: DialogueSession) -> SessionRead:
    summary = session_summary(session)
    brief = session.brief or {}
    public_brief = {
        key: value for key, value in brief.items() if not key.startswith("_")
    }
    return SessionRead(
        **summary.model_dump(),
        messages=[MessageRead.model_validate(message) for message in session.messages],
        brief=public_brief,
        structure=(
            StructurePayload.model_validate(session.structure)
            if session.structure
            else None
        ),
        tz_documents=[tz_read(tz) for tz in session.tz_documents],
    )


def project_detail(project: Project) -> ProjectDetail:
    base = project_read(project)
    return ProjectDetail(
        **base.model_dump(),
        documents=[document_read(document) for document in project.documents],
        sessions=[session_summary(session) for session in project.sessions],
    )
