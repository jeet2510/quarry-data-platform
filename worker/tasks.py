import logging
import traceback
import uuid
from datetime import datetime, timezone

from sqlalchemy import create_engine
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

import config
from celery_app import celery_app
from models import ScrapedEntity, ScrapeJob, User
from models.crypto import decrypt
from scraper.base import ScraperError
from scraper.http import Fetcher
from scraper.registry import get_scraper_class

log = logging.getLogger(__name__)
engine = create_engine(config.DATABASE_URL_SYNC, pool_pre_ping=True, pool_size=5)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _flush(db: Session, job: ScrapeJob, buffer: list[dict]) -> int:
    """Insert a batch; duplicates (same user + content_hash) are skipped. Returns rows actually inserted."""
    if not buffer:
        return 0
    now = _now()
    rows = [{**r, "id": uuid.uuid4(), "job_id": job.id, "user_id": job.user_id, "scraped_at": now, "is_imported": False}
            for r in buffer]
    stmt = (pg_insert(ScrapedEntity).values(rows)
            .on_conflict_do_nothing(index_elements=["user_id", "content_hash"]).returning(ScrapedEntity.id))
    return len(db.execute(stmt).all())


@celery_app.task(name="worker.run_scrape_job", bind=True)
def run_scrape_job(self, job_id: str) -> dict:
    with Session(engine) as db:
        job = db.get(ScrapeJob, uuid.UUID(job_id))
        if job is None or job.status != "pending":
            return {"skipped": True}

        job.status, job.started_at, job.progress = "running", _now(), 0
        db.commit()

        fetcher = None
        try:
            extra = job.extra_factors or {}
            fetcher = Fetcher(delay=float(extra.get("request_delay_seconds", 1.0)), render_js=bool(extra.get("render_js")))
            secrets: dict[str, str] = {}
            owner = db.get(User, job.user_id)
            if owner and owner.google_maps_api_key_enc:
                key = decrypt(owner.google_maps_api_key_enc)
                if key:
                    secrets["google_maps_api_key"] = key
            scraper = get_scraper_class(job.source)(
                job.location_params or {}, job.category_params or {}, extra, fetcher, secrets=secrets
            )

            inserted, buffer = 0, []
            for row in scraper.run():
                buffer.append(row)
                if len(buffer) >= config.FLUSH_EVERY:
                    inserted += _flush(db, job, buffer)
                    buffer.clear()
                    job.records_found, job.progress = inserted, scraper.progress_pct()
                    db.commit()
            inserted += _flush(db, job, buffer)

            job.records_found, job.progress = inserted, 100
            job.status, job.completed_at = "completed", _now()
            db.commit()
            return {"job_id": job_id, "records": inserted}

        except Exception as exc:
            db.rollback()
            log.exception("Job %s failed", job_id)
            message = str(exc) if isinstance(exc, ScraperError) else traceback.format_exc()[-4000:]
            fresh = db.get(ScrapeJob, uuid.UUID(job_id))  # may be gone if the user deleted it mid-run
            if fresh is not None:
                fresh.status, fresh.completed_at, fresh.error_log = "failed", _now(), message
                db.commit()
            return {"job_id": job_id, "error": str(exc)}
        finally:
            if fetcher:
                fetcher.close()
