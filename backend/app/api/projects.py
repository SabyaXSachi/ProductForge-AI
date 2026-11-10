"""Projects API."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.core.utils import utcnow
from app.database.db import get_db
from app.models import Generation, Image, Project
from app.schemas.common import ProjectCreate, ProjectDetail, ProjectOut, ProjectUpdate

router = APIRouter(prefix="/api/projects", tags=["projects"])


def _counts(db: Session, project_id: str) -> tuple[int, int]:
    sketches = db.scalar(
        select(func.count(Image.id)).where(Image.project_id == project_id,
                                           Image.kind.in_(["sketch", "processed"]))
    ) or 0
    renders = db.scalar(
        select(func.count(Image.id)).where(Image.project_id == project_id, Image.kind == "generated")
    ) or 0
    return int(sketches), int(renders)


def _to_out(db: Session, project: Project) -> ProjectOut:
    sketches, renders = _counts(db, project.id)
    return ProjectOut(
        id=project.id,
        name=project.name,
        description=project.description,
        category=project.category,
        created_at=project.created_at,
        updated_at=project.updated_at,
        sketch_count=sketches,
        render_count=renders,
    )


@router.get("")
def list_projects(
    search: str = "",
    category: str = "",
    sort: str = "updated_desc",
    db: Session = Depends(get_db),
) -> list[ProjectOut]:
    stmt = select(Project)
    if search:
        like = f"%{search}%"
        stmt = stmt.where(or_(Project.name.ilike(like), Project.description.ilike(like)))
    if category and category != "all":
        stmt = stmt.where(Project.category == category)
    if sort == "name":
        stmt = stmt.order_by(Project.name)
    elif sort == "created_desc":
        stmt = stmt.order_by(Project.created_at.desc())
    else:
        stmt = stmt.order_by(Project.updated_at.desc())
    return [_to_out(db, p) for p in db.scalars(stmt).all()]


@router.post("")
def create_project(payload: ProjectCreate, db: Session = Depends(get_db)) -> ProjectOut:
    project = Project(name=payload.name, description=payload.description, category=payload.category)
    db.add(project)
    db.commit()
    db.refresh(project)
    return _to_out(db, project)


@router.get("/{project_id}")
def get_project(project_id: str, db: Session = Depends(get_db)) -> ProjectDetail:
    project = db.get(Project, project_id)
    if project is None:
        raise NotFoundError("Project not found.")
    sketches = db.scalars(
        select(Image).where(Image.project_id == project.id,
                            Image.kind.in_(["sketch", "processed"]))
        .order_by(Image.created_at.desc())
    ).all()
    renders = db.scalars(
        select(Image).where(Image.project_id == project.id, Image.kind == "generated")
        .order_by(Image.created_at.desc())
    ).all()
    base = _to_out(db, project)
    from app.api.serializers import image_to_out

    return ProjectDetail(
        **base.model_dump(),
        sketches=[image_to_out(i) for i in sketches],
        renders=[image_to_out(i) for i in renders],
    )


@router.patch("/{project_id}")
def update_project(project_id: str, payload: ProjectUpdate,
                   db: Session = Depends(get_db)) -> ProjectOut:
    project = db.get(Project, project_id)
    if project is None:
        raise NotFoundError("Project not found.")
    if payload.name is not None:
        project.name = payload.name
    if payload.description is not None:
        project.description = payload.description
    if payload.category is not None:
        project.category = payload.category
    project.updated_at = utcnow()
    db.commit()
    db.refresh(project)
    return _to_out(db, project)


@router.delete("/{project_id}")
def delete_project(project_id: str, db: Session = Depends(get_db)) -> dict:
    project = db.get(Project, project_id)
    if project is None:
        raise NotFoundError("Project not found.")
    # Unlink images/generations rather than cascading file deletion; history
    # items remain accessible but detached.
    db.query(Image).filter(Image.project_id == project.id).update(
        {Image.project_id: None}, synchronize_session=False
    )
    db.query(Generation).filter(Generation.project_id == project.id).update(
        {Generation.project_id: None}, synchronize_session=False
    )
    db.delete(project)
    db.commit()
    return {"ok": True}
