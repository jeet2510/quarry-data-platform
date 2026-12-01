import uuid
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from api.deps import get_current_user
from core.sources import SOURCES
from db import get_db
from models import ScrapeJob, User
from schemas import JobCreate, JobOut
from services.queue import enqueue_scrape

router = APIRouter(prefix="/jobs", tags=["jobs"])


def _job_out(job: ScrapeJob, owner_email: Optional[str] = None) -> JobOut:
    out = JobOut.model_validate(job)
    out.owner_email = owner_email
    return out


async def get_job_or_404(db: AsyncSession, job_id: uuid.UUID, user: User) -> ScrapeJob:
    """Standard users only ever 'see' their own jobs (404, not 403, to avoid leaking existence)."""
    job = await db.get(ScrapeJob, job_id)
    if job is None or (user.role != "admin" and job.user_id != user.id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Job not found")
    return job


@router.get("/sources")
async def list_sources(_: User = Depends(get_current_user)):
    return SOURCES


@router.post("", response_model=JobOut, status_code=status.HTTP_201_CREATED)
async def create_job(body: JobCreate, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if body.source == "google_places" and not user.google_maps_api_key_enc:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Add your Google Maps API key in Settings before using this source.")
    job = ScrapeJob(
        user_id=user.id,
        name=body.name,
        source=body.source,
        status="pending",
        location_params=body.location.model_dump(mode="json"),
        category_params=body.category.model_dump(mode="json"),
        extra_factors=body.extra.model_dump(mode="json"),
    )
    db.add(job)
    await db.commit()
    try:
        await run_in_threadpool(enqueue_scrape, str(job.id))
    except Exception as exc:  # broker unreachable
        job.status = "failed"
        job.error_log = f"Could not enqueue job: {exc}"
        await db.commit()
    return _job_out(job, user.email)


@router.get("", response_model=list[JobOut])
async def list_jobs(
    status_: Optional[Literal["pending", "running", "completed", "failed"]] = Query(None, alias="status"),
    user_id: Optional[uuid.UUID] = Query(None, description="Admins only"),
    limit: int = Query(50, ge=1, le=200),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(ScrapeJob, User.email).join(User, User.id == ScrapeJob.user_id)
    if user.role != "admin":
        stmt = stmt.where(ScrapeJob.user_id == user.id)
    elif user_id:
        stmt = stmt.where(ScrapeJob.user_id == user_id)
    if status_:
        stmt = stmt.where(ScrapeJob.status == status_)
    rows = (await db.execute(stmt.order_by(ScrapeJob.created_at.desc()).limit(limit))).all()
    return [_job_out(j, email) for j, email in rows]


@router.get("/{job_id}", response_model=JobOut)
async def get_job(job_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    job = await get_job_or_404(db, job_id, user)
    owner = await db.scalar(select(User.email).where(User.id == job.user_id))
    return _job_out(job, owner)


@router.delete("/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_job(job_id: uuid.UUID, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    job = await get_job_or_404(db, job_id, user)
    await db.delete(job)  # scraped_entities.job_id has ON DELETE CASCADE
    await db.commit()
