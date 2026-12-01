import uuid
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import get_current_user
from db import get_db
from models import ScrapedEntity as E
from models import User
from models.utils import compute_content_hash, quality_score
from models.utils import QUALITY_WEIGHTS
from schemas import BulkDelete, EntityOut, EntityPage, EntityUpdate, Facets
from services.query import DataFilters, order_clause

router = APIRouter(prefix="/data", tags=["data"])


async def get_entity_or_404(db: AsyncSession, entity_id: uuid.UUID, user: User) -> E:
    ent = await db.get(E, entity_id)
    if ent is None or (user.role != "admin" and ent.user_id != user.id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Record not found")
    return ent


@router.get("", response_model=EntityPage)
async def list_data(
    filters: DataFilters = Depends(),
    sort_by: str = Query("scraped_at"),
    sort_dir: Literal["asc", "desc"] = Query("desc"),
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=200),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    total = await db.scalar(filters.apply(select(func.count(E.id)), user)) or 0
    stmt = (
        filters.apply(select(E, User.email).join(User, User.id == E.user_id), user)
        .order_by(order_clause(sort_by, sort_dir), E.id)
        .limit(page_size)
        .offset((page - 1) * page_size)
    )
    items = []
    for ent, email in (await db.execute(stmt)).all():
        out = EntityOut.model_validate(ent)
        out.owner_email = email
        items.append(out)
    return EntityPage(items=items, total=total, page=page, page_size=page_size)


@router.get("/facets", response_model=Facets)
async def facets(filters: DataFilters = Depends(), user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    """Distinct values for filter dropdowns (scoped by role; honours user_id for admins)."""
    async def distinct(col):
        stmt = filters.apply(select(col).where(col.is_not(None)), user).distinct().order_by(col).limit(300)
        return [v for v in (await db.scalars(stmt)).all() if v]

    return Facets(categories=await distinct(E.category), countries=await distinct(E.country), cities=await distinct(E.city))


@router.post("/bulk-delete")
async def bulk_delete(body: BulkDelete, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    stmt = delete(E).where(E.id.in_(body.ids))
    if user.role != "admin":
        stmt = stmt.where(E.user_id == user.id)
    result = await db.execute(stmt)
    await db.commit()
    return {"deleted": result.rowcount}


@router.get("/{entity_id}", response_model=EntityOut)
async def get_entity(entity_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return await get_entity_or_404(db, entity_id, user)


@router.patch("/{entity_id}", response_model=EntityOut)
async def update_entity(
    entity_id: uuid.UUID, body: EntityUpdate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)
):
    ent = await get_entity_or_404(db, entity_id, user)
    changes = body.model_dump(exclude_unset=True)
    if "title" in changes and not changes["title"]:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "Title cannot be empty")
    for key, value in changes.items():
        setattr(ent, key, value if value != "" else None)
    ent.content_hash = compute_content_hash(ent.title, ent.source_url, ent.website_url, ent.city, ent.postal_code)
    ent.data_quality_score = quality_score({k: getattr(ent, k) for k in QUALITY_WEIGHTS})
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Another record with the same identity already exists")
    return ent


@router.delete("/{entity_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_entity(entity_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    ent = await get_entity_or_404(db, entity_id, user)
    await db.delete(ent)
    await db.commit()
