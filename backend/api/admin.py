import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from api.deps import require_admin
from db import get_db
from models import ScrapedEntity as E
from models import ScrapeJob, User
from schemas import UserAdminOut, UserUpdate

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(require_admin)])


@router.get("/users", response_model=list[UserAdminOut])
async def list_users(db: AsyncSession = Depends(get_db)):
    jobs = select(ScrapeJob.user_id, func.count().label("n")).group_by(ScrapeJob.user_id).subquery()
    recs = (
        select(E.user_id, func.count().label("n"), func.avg(E.data_quality_score).label("q"))
        .group_by(E.user_id).subquery()
    )
    stmt = (
        select(User, func.coalesce(jobs.c.n, 0), func.coalesce(recs.c.n, 0), recs.c.q)
        .outerjoin(jobs, jobs.c.user_id == User.id)
        .outerjoin(recs, recs.c.user_id == User.id)
        .order_by(User.created_at.desc())
    )
    out = []
    for user, n_jobs, n_records, avg_q in (await db.execute(stmt)).all():
        item = UserAdminOut.model_validate(user)
        item.total_jobs, item.total_records = int(n_jobs), int(n_records)
        item.avg_quality = round(float(avg_q), 3) if avg_q is not None else None
        out.append(item)
    return out


@router.patch("/users/{user_id}", response_model=UserAdminOut)
async def update_user(
    user_id: uuid.UUID, body: UserUpdate, admin: User = Depends(require_admin), db: AsyncSession = Depends(get_db)
):
    target = await db.get(User, user_id)
    if not target:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "User not found")
    if target.id == admin.id and (body.is_active is False or body.role == "user"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "You cannot deactivate or demote your own account")
    if body.role is not None:
        target.role = body.role
    if body.is_active is not None:
        target.is_active = body.is_active
    await db.commit()
    return UserAdminOut.model_validate(target)


@router.get("/stats")
async def stats(db: AsyncSession = Depends(get_db)):
    by_status = dict((await db.execute(select(ScrapeJob.status, func.count()).group_by(ScrapeJob.status))).all())
    return {
        "users": await db.scalar(select(func.count(User.id))) or 0,
        "active_users": await db.scalar(select(func.count(User.id)).where(User.is_active.is_(True))) or 0,
        "jobs": by_status,
        "records": await db.scalar(select(func.count(E.id))) or 0,
        "avg_quality": await db.scalar(select(func.avg(E.data_quality_score))),
    }
