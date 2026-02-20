from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app import models, schemas

router = APIRouter(prefix="/analytics", tags=["Analytics"])


@router.get(
    "/{url_id}",
    response_model=schemas.AnalyticsOut,
    summary="Analytics de um link",
)
def get_analytics(
    url_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user),
):
    """
    Retorna analytics completos de um link:
    - Total de cliques e IPs únicos
    - Cliques por dia (últimos 30 dias)
    - Top 5 referrers
    - 10 visitas mais recentes
    """
    url = (
        db.query(models.URL)
        .filter(models.URL.id == url_id, models.URL.user_id == current_user.id)
        .first()
    )
    if not url:
        raise HTTPException(status_code=404, detail="Link não encontrado")

    # Total clicks
    total_clicks = (
        db.query(func.count(models.Visit.id))
        .filter(models.Visit.url_id == url_id)
        .scalar()
        or 0
    )

    # Unique IPs
    unique_ips = (
        db.query(func.count(func.distinct(models.Visit.ip_address)))
        .filter(models.Visit.url_id == url_id)
        .scalar()
        or 0
    )

    # Clicks grouped by day (last 30 days, most recent first)
    clicks_rows = (
        db.query(
            func.date(models.Visit.created_at).label("date"),
            func.count(models.Visit.id).label("count"),
        )
        .filter(models.Visit.url_id == url_id)
        .group_by(func.date(models.Visit.created_at))
        .order_by(func.date(models.Visit.created_at).desc())
        .limit(30)
        .all()
    )
    clicks_by_day = [
        schemas.ClicksByDay(date=row.date, count=row.count) for row in clicks_rows
    ]

    # Top 5 referers
    referer_rows = (
        db.query(
            models.Visit.referer,
            func.count(models.Visit.id).label("count"),
        )
        .filter(
            models.Visit.url_id == url_id,
            models.Visit.referer.isnot(None),
        )
        .group_by(models.Visit.referer)
        .order_by(func.count(models.Visit.id).desc())
        .limit(5)
        .all()
    )
    top_referers = [
        schemas.TopReferer(referer=r.referer, count=r.count) for r in referer_rows
    ]

    # 10 most recent visits
    recent_visits = (
        db.query(models.Visit)
        .filter(models.Visit.url_id == url_id)
        .order_by(models.Visit.created_at.desc())
        .limit(10)
        .all()
    )

    return schemas.AnalyticsOut(
        url_id=url.id,
        short_code=url.short_code,
        original_url=url.original_url,
        total_clicks=total_clicks,
        unique_ips=unique_ips,
        clicks_by_day=clicks_by_day,
        top_referers=top_referers,
        recent_visits=[schemas.VisitOut.model_validate(v) for v in recent_visits],
    )
