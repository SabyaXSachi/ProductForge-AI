"""Generation model — one request to a provider; outputs are linked Image rows."""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Index, Integer, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.utils import new_id, utcnow
from app.database.db import Base


class Generation(Base):
    __tablename__ = "generations"

    id: Mapped[str] = mapped_column(String(32), primary_key=True, default=lambda: new_id("gen"))
    project_id: Mapped[Optional[str]] = mapped_column(
        String(32), ForeignKey("projects.id", ondelete="SET NULL"), nullable=True
    )
    sketch_image_id: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    name: Mapped[str] = mapped_column(String(200), default="")

    # pending | processing | succeeded | failed | canceled
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    provider: Mapped[str] = mapped_column(String(40), nullable=False)
    model: Mapped[str] = mapped_column(String(120), nullable=False)

    prompt: Mapped[str] = mapped_column(Text, default="")
    negative_prompt: Mapped[str] = mapped_column(Text, default="")
    # Full request settings for reproducibility: category, material, colour,
    # finish, lighting, background, camera, style, size, seed, strength, etc.
    settings: Mapped[dict] = mapped_column(JSON, default=dict)

    provider_job_id: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    batch_id: Mapped[Optional[str]] = mapped_column(String(40), nullable=True, index=True)
    parent_generation_id: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    attempt: Mapped[int] = mapped_column(Integer, default=1)

    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    error_code: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)

    cost_estimate: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    currency: Mapped[str] = mapped_column(String(8), default="USD")
    cost_is_estimate: Mapped[bool] = mapped_column(Boolean, default=True)
    duration_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)

    started_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow
    )

    outputs = relationship(
        "Image",
        foreign_keys="Image.generation_id",
        back_populates="generation",
        order_by="Image.created_at",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("ix_generations_project", "project_id"),
        Index("ix_generations_created", "created_at"),
        Index("ix_generations_provider", "provider"),
    )
