from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Project
from ..schemas import (
    DemoCaseRead,
    DocumentRead,
    ProjectCreate,
    ProjectDetail,
    ProjectRead,
    ProjectUpdate,
)
from ..services.documents import DocumentError, store_upload
from ..services.samples import SAMPLES, create_demo_project
from .deps import get_project_or_404
from .serializers import document_read, project_detail, project_read

router = APIRouter(tags=["projects"])


@router.get("/projects", response_model=list[ProjectRead])
def list_projects(
    q: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> list[ProjectRead]:
    statement = select(Project).order_by(Project.updated_at.desc()).offset(offset).limit(limit)
    if q:
        pattern = f"%{q.strip()}%"
        statement = statement.where(
            or_(Project.name.ilike(pattern), Project.description.ilike(pattern))
        )
    return [project_read(project) for project in db.scalars(statement).all()]


@router.post("/projects", response_model=ProjectRead, status_code=201)
def create_project(payload: ProjectCreate, db: Session = Depends(get_db)) -> ProjectRead:
    project = Project(
        name=payload.name.strip(),
        description=payload.description.strip(),
        customer=payload.customer.strip(),
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return project_read(project)


@router.get("/demo-cases", response_model=list[DemoCaseRead])
def list_demo_case_details() -> list[DemoCaseRead]:
    return [
        DemoCaseRead(
            key=sample.key,
            title=sample.title,
            description=sample.description,
        )
        for sample in SAMPLES.values()
    ]


@router.get("/projects/demo", response_model=list[str])
def list_demo_cases() -> list[str]:
    return list(SAMPLES)


@router.post("/projects/demo", response_model=ProjectRead, status_code=201)
def create_demo(
    case: str = Query(default="assembly"),
    db: Session = Depends(get_db),
) -> ProjectRead:
    try:
        project = create_demo_project(db, case)
    except KeyError as exc:
        available = ", ".join(SAMPLES)
        raise HTTPException(
            status_code=404,
            detail=f"Демо-кейс «{case}» не найден. Доступно: {available}.",
        ) from exc
    return project_read(project)


@router.get("/projects/{project_id}", response_model=ProjectDetail)
def get_project(project_id: int, db: Session = Depends(get_db)) -> ProjectDetail:
    return project_detail(get_project_or_404(db, project_id))


@router.patch("/projects/{project_id}", response_model=ProjectRead)
def update_project(
    project_id: int,
    payload: ProjectUpdate,
    db: Session = Depends(get_db),
) -> ProjectRead:
    project = get_project_or_404(db, project_id)
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        if value is not None:
            setattr(project, key, value.strip() if isinstance(value, str) else value)
    db.commit()
    db.refresh(project)
    return project_read(project)


@router.delete("/projects/{project_id}", status_code=204)
def delete_project(project_id: int, db: Session = Depends(get_db)) -> None:
    project = get_project_or_404(db, project_id)
    db.delete(project)
    db.commit()


@router.post(
    "/projects/{project_id}/documents",
    response_model=list[DocumentRead],
    status_code=201,
)
def upload_documents(
    project_id: int,
    files: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
) -> list[DocumentRead]:
    project = get_project_or_404(db, project_id)
    if not files:
        raise HTTPException(status_code=400, detail="Не передано ни одного файла.")

    stored = []
    try:
        for upload in files:
            stored.append(store_upload(db, project.id, upload))
    except DocumentError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    return [document_read(document) for document in stored]
