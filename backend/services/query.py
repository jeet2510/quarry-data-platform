"""Shared filtering / scoping for scraped-entity queries (list, export, admin)."""
import uuid
from datetime import date, datetime, time, timedelta, timezone
from typing import Optional

from fastapi import Query
from sqlalchemy import Select

from models import ScrapedEntity as E
from models import User

SORTABLE = {
    "title": E.title,
    "category": E.category,
    "city": E.city,
    "country": E.country,
    "rating": E.rating,
    "review_count": E.review_count,
    "price_numeric": E.price_numeric,
    "data_quality_score": E.data_quality_score,
    "scraped_at": E.scraped_at,
}


def _like(col, value: str):
    escaped = value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return col.ilike(f"%{escaped}%", escape="\\")


class DataFilters:
    """FastAPI dependency: `filters: DataFilters = Depends()`."""

    def __init__(
        self,
        q: Optional[str] = Query(None, max_length=200, description="Search title/category/city/website/email"),
        job_id: Optional[uuid.UUID] = Query(None),
        user_id: Optional[uuid.UUID] = Query(None, description="Admins only; ignored for standard users"),
        category: Optional[str] = Query(None, max_length=255),
        sub_category: Optional[str] = Query(None, max_length=255),
        country: Optional[str] = Query(None, max_length=100),
        state: Optional[str] = Query(None, max_length=100),
        city: Optional[str] = Query(None, max_length=150),
        min_quality: Optional[float] = Query(None, ge=0, le=1),
        date_from: Optional[date] = Query(None),
        date_to: Optional[date] = Query(None),
        is_imported: Optional[bool] = Query(None),
    ):
        self.q, self.job_id, self.user_id = q, job_id, user_id
        self.category, self.sub_category = category, sub_category
        self.country, self.state, self.city = country, state, city
        self.min_quality, self.date_from, self.date_to = min_quality, date_from, date_to
        self.is_imported = is_imported

    def apply(self, stmt: Select, user: User) -> Select:
        # ---- RBAC scoping: this is the single place data visibility is decided ----
        if user.role != "admin":
            stmt = stmt.where(E.user_id == user.id)
        elif self.user_id:
            stmt = stmt.where(E.user_id == self.user_id)

        if self.q:
            term = self.q.strip()
            stmt = stmt.where(
                _like(E.title, term) | _like(E.category, term) | _like(E.city, term)
                | _like(E.website_url, term) | _like(E.contact_email, term)
            )
        if self.job_id:
            stmt = stmt.where(E.job_id == self.job_id)
        for col, val in ((E.category, self.category), (E.sub_category, self.sub_category),
                         (E.country, self.country), (E.state, self.state), (E.city, self.city)):
            if val:
                stmt = stmt.where(_like(col, val))
        if self.min_quality is not None:
            stmt = stmt.where(E.data_quality_score >= self.min_quality)
        if self.date_from:
            stmt = stmt.where(E.scraped_at >= datetime.combine(self.date_from, time.min, tzinfo=timezone.utc))
        if self.date_to:
            stmt = stmt.where(E.scraped_at < datetime.combine(self.date_to + timedelta(days=1), time.min, tzinfo=timezone.utc))
        if self.is_imported is not None:
            stmt = stmt.where(E.is_imported == self.is_imported)
        return stmt


def order_clause(sort_by: str, sort_dir: str):
    col = SORTABLE.get(sort_by, E.scraped_at)
    return (col.asc() if sort_dir == "asc" else col.desc()).nulls_last()
