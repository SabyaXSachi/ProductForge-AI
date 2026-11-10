"""Materials API."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.database.db import get_db
from app.core.errors import NotFoundError, ValidationError
from app.models import Material
from app.schemas.common import MaterialCreate, MaterialOut, MaterialUpdate

router = APIRouter(prefix="/api/materials", tags=["materials"])


@router.get("")
def list_materials(search: str = "", category: str = "",
                   db: Session = Depends(get_db)) -> list[MaterialOut]:
    stmt = select(Material).order_by(Material.name)
    if search:
        like = f"%{search}%"
        stmt = stmt.where(or_(Material.name.ilike(like), Material.description.ilike(like),
                              Material.prompt_description.ilike(like)))
    if category and category != "all":
        stmt = stmt.where(Material.category == category)
    return [MaterialOut.model_validate(m) for m in db.scalars(stmt).all()]


@router.post("")
def create_material(payload: MaterialCreate, db: Session = Depends(get_db)) -> MaterialOut:
    existing = db.scalar(select(Material).where(Material.name == payload.name))
    if existing is not None:
        raise ValidationError(f"A material named '{payload.name}' already exists.")
    material = Material(**payload.model_dump(), is_custom=True)
    db.add(material)
    db.commit()
    db.refresh(material)
    return MaterialOut.model_validate(material)


@router.patch("/{material_id}")
def update_material(material_id: str, payload: MaterialUpdate,
                    db: Session = Depends(get_db)) -> MaterialOut:
    material = db.get(Material, material_id)
    if material is None:
        raise NotFoundError("Material not found.")
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(material, key, value)
    db.commit()
    db.refresh(material)
    return MaterialOut.model_validate(material)


@router.delete("/{material_id}")
def delete_material(material_id: str, db: Session = Depends(get_db)) -> dict:
    material = db.get(Material, material_id)
    if material is None:
        raise NotFoundError("Material not found.")
    db.delete(material)
    db.commit()
    return {"ok": True}
