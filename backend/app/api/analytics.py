"""Analytics API — all statistics computed from real application data."""
from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends
from sqlalchemy import distinct, func, select
from sqlalchemy.orm import Session

from app.core.utils import utcnow
from app.database.db import get_db
from app.models import ActivityLog, Generation, Image, Material, Project
from app.schemas.providers import AnalyticsSummary

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/summary")
def analytics_summary(db: Session = Depends(get_db)) -> AnalyticsSummary:
    now = utcnow()

    totals = {
        "projects": int(db.scalar(select(func.count(Project.id))) or 0),
        "generations": int(db.scalar(select(func.count(Generation.id))) or 0),
        "images": int(db.scalar(select(func.count(Image.id))) or 0),
        "materials": int(db.scalar(select(func.count(Material.id))) or 0),
        "sketches": int(db.scalar(select(func.count(Image.id)).where(Image.kind.in_(["sketch", "processed"]))) or 0),
        "renders": int(db.scalar(select(func.count(Image.id)).where(Image.kind == "generated")) or 0),
    }

    status_rows = db.execute(
        select(Generation.status, func.count(Generation.id)).group_by(Generation.status)
    ).all()
    by_status = {status: int(count) for status, count in status_rows}

    succeeded = by_status.get("succeeded", 0)
    failed = by_status.get("failed", 0)
    totals["success_rate"] = round(succeeded / (succeeded + failed), 4) if (succeeded + failed) else None

    # Settings JSON is a dict; category/material live inside it.
    categories: dict[str, int] = {}
    materials: dict[str, int] = {}
    for (settings_json,) in db.execute(select(Generation.settings)).all():
        if not isinstance(settings_json, dict):
            continue
        cat = settings_json.get("product_category")
        if cat:
            categories[cat] = categories.get(cat, 0) + 1
        mat = settings_json.get("material")
        if mat:
            materials[mat] = materials.get(mat, 0) + 1

    provider_rows = db.execute(
        select(Generation.provider, func.count(Generation.id)).group_by(Generation.provider)
    ).all()
    by_provider = {provider: int(count) for provider, count in provider_rows}

    # 14-day timeline of generation volume and outcomes
    timeline = []
    for day_offset in range(13, -1, -1):
        day_start = (now - timedelta(days=day_offset)).replace(hour=0, minute=0, second=0, microsecond=0)
        day_end = day_start + timedelta(days=1)
        day_rows = db.execute(
            select(Generation.status, func.count(Generation.id))
            .where(Generation.created_at >= day_start, Generation.created_at < day_end)
            .group_by(Generation.status)
        ).all()
        counts = {status: int(count) for status, count in day_rows}
        timeline.append({
            "date": day_start.date().isoformat(),
            "total": sum(counts.values()),
            "succeeded": counts.get("succeeded", 0),
            "failed": counts.get("failed", 0),
        })

    cost_total = db.scalar(select(func.sum(Generation.cost_estimate))) or 0.0
    cost_by_provider_rows = db.execute(
        select(Generation.provider, func.sum(Generation.cost_estimate))
        .group_by(Generation.provider)
    ).all()
    cost = {
        "total": round(float(cost_total), 4),
        "currency": "USD",
        "is_estimate": True,
        "by_provider": {p: round(float(c or 0), 4) for p, c in cost_by_provider_rows},
        "avg_per_generation": round(
            float(cost_total) / succeeded, 4
        ) if succeeded else None,
    }

    activity = db.scalars(
        select(ActivityLog).order_by(ActivityLog.created_at.desc()).limit(12)
    ).all()
    recent_activity = [
        {"type": a.type, "message": a.message, "created_at": a.created_at.isoformat()}
        for a in activity
    ]

    # Average duration of successful generations
    avg_duration = db.scalar(
        select(func.avg(Generation.duration_ms)).where(Generation.status == "succeeded")
    )

    totals["avg_duration_ms"] = int(avg_duration) if avg_duration else None

    return AnalyticsSummary(
        totals=totals,
        by_status=by_status,
        by_category=dict(sorted(categories.items(), key=lambda kv: -kv[1])),
        by_material=dict(sorted(materials.items(), key=lambda kv: -kv[1])),
        by_provider=by_provider,
        timeline=timeline,
        cost=cost,
        recent_activity=recent_activity,
    )
