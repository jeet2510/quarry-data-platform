"""Import / export endpoints. Registered BEFORE api.data so '/data/export' isn't read as '/data/{id}'."""
import json
from datetime import datetime, timezone
from typing import Literal, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from api.deps import get_current_user
from core.config import get_settings
from db import get_db
from models import ScrapedEntity as E
from models import User
from schemas import ImportReport
from services import exporter, importer
from services.query import DataFilters, order_clause

router = APIRouter(prefix="/data", tags=["import-export"])


@router.get("/export")
async def export_data(
    format: Literal["csv", "json", "xlsx", "parquet"] = Query("csv"),
    filters: DataFilters = Depends(),
    sort_by: str = Query("scraped_at"),
    sort_dir: Literal["asc", "desc"] = Query("desc"),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Exports exactly what the same filters would list (scoped by role). Use job_id for a single job."""
    limit = get_settings().max_export_rows
    stmt = filters.apply(select(E), user).order_by(order_clause(sort_by, sort_dir)).limit(limit)
    rows = (await db.scalars(stmt)).all()
    df = await run_in_threadpool(exporter.to_dataframe, rows)
    payload = await run_in_threadpool(exporter.render, df, format)
    media, ext = exporter.FORMATS[format]
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    return Response(
        content=payload,
        media_type=media,
        headers={
            "Content-Disposition": f'attachment; filename="datatrawl-{stamp}.{ext}"',
            "X-Row-Count": str(len(rows)),
            "Access-Control-Expose-Headers": "Content-Disposition, X-Row-Count",
        },
    )


@router.post("/import", response_model=ImportReport)
async def import_data(
    file: UploadFile = File(...),
    mapping: Optional[str] = Form(None, description='Optional JSON object {"file column": "target field"}'),
    dry_run: bool = Form(False),
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    settings = get_settings()
    content = await file.read(settings.max_import_mb * 1024 * 1024 + 1)
    if len(content) > settings.max_import_mb * 1024 * 1024:
        raise HTTPException(status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, f"File exceeds {settings.max_import_mb} MB")

    override = None
    if mapping:
        try:
            override = json.loads(mapping)
            if not isinstance(override, dict):
                raise ValueError
        except ValueError:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "mapping must be a JSON object")

    try:
        records = await run_in_threadpool(importer.parse_upload, file.filename or "upload", content)
    except Exception as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, f"Could not read file: {exc}")
    if not records:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "The file contains no rows")

    return await importer.run_import(
        db, user_id=user.id, filename=file.filename or "upload", records=records, override=override, dry_run=dry_run
    )
