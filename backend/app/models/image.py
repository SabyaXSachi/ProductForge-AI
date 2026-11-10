"""Image model — file metadata; binaries live on disk under the data directory."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, Index, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.utils import new_id, utcnow
from app.database.db import Base


class Image(Base):
    __tablename__ = "images"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: new_id("img"))
    # sketch | processed | generated | reference
    kind: Mapped[str] = mapped_column(String(20), nullable=False, default="sketch")
    project_id: Mapped[Optional[str]] = mapped_column(
        String(32), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True
    )
    generation_id: Mapped[Optional[str]] = mapped_column(
        String(32), ForeignKey("generations.id", ondelete="CASCADE"), nullable=True
    )
    source_image_id: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)

    original_filename: Mapped[str] = mapped_column(String(300), default="")
    stored_path: Mapped[str] = mapped_column(String(500), nullable=False)  # relative to data dir
    mime_type: Mapped[str] = mapped_column(String(80), default="image/png")
    width: Mapped[int] = mapped_column(Integer, default=0)
    height: Mapped[int] = mapped_column(Integer, default=0)
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    meta: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)

    generation = relationship("Generation", foreign_keys=[generation_id], back_populates="outputs")

    __table_args__ = (
        Index("ix_images_project", "project_id"),
        Index("ix_images_generation", "generation_id"),
        Index("ix_images_kind", "kind"),
    )
