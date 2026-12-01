"""CSV/JSON bulk-import: parse -> map columns -> validate (Pydantic) -> dedupe -> insert."""
from __future__ import annotations

import io
import json
import math
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

import pandas as pd
from pydantic import BaseModel, Field, ValidationError, field_validator
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from models import ScrapedEntity as E
from models.utils import compute_content_hash, quality_score
from schemas import ImportReport, ImportRowError

ALIASES = {
    "name": "title", "business_name": "title", "company": "title", "product": "title", "product_name": "title",
    "subcategory": "sub_category", "sub_cat": "sub_category",
    "region": "state", "province": "state",
    "zip": "postal_code", "zipcode": "postal_code", "zip_code": "postal_code", "postcode": "postal_code", "postal": "postal_code",
    "lat": "latitude", "lng": "longitude", "lon": "longitude", "long": "longitude",
    "reviews": "review_count", "num_reviews": "review_count", "number_of_reviews": "review_count",
    "price": "price_numeric", "cost": "price_numeric",
    "email": "contact_email", "phone": "contact_phone", "telephone": "contact_phone", "tel": "contact_phone",
    "website": "website_url", "url": "website_url", "site": "website_url", "link": "source_url",
}
_BLANKS = {"", "nan", "none", "null", "n/a", "na", "nat"}
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ImportRow(BaseModel):
    title: str = Field(min_length=1, max_length=512)
    category: Optional[str] = Field(None, max_length=255)
    sub_category: Optional[str] = Field(None, max_length=255)
    country: Optional[str] = Field(None, max_length=100)
    state: Optional[str] = Field(None, max_length=100)
    city: Optional[str] = Field(None, max_length=150)
    postal_code: Optional[str] = Field(None, max_length=32)
    latitude: Optional[float] = Field(None, ge=-90, le=90)
    longitude: Optional[float] = Field(None, ge=-180, le=180)
    rating: Optional[float] = Field(None, ge=0)
    review_count: Optional[int] = Field(None, ge=0)
    price_numeric: Optional[float] = Field(None, ge=0)
    currency: Optional[str] = Field(None, max_length=8)
    contact_email: Optional[str] = Field(None, max_length=320)
    contact_phone: Optional[str] = Field(None, max_length=64)
    website_url: Optional[str] = None
    source_url: Optional[str] = None
    raw_attributes: dict[str, Any] = Field(default_factory=dict)

    @field_validator("*", mode="before")
    @classmethod
    def _blank_to_none(cls, v: Any) -> Any:
        if v is None:
            return None
        if isinstance(v, float) and math.isnan(v):
            return None
        if isinstance(v, str):
            v = v.strip()
            if v.lower() in _BLANKS:
                return None
        return v

    @field_validator("price_numeric", "rating", mode="before")
    @classmethod
    def _numeric_text(cls, v: Any) -> Any:
        if isinstance(v, str):
            cleaned = re.sub(r"[^0-9.\-]", "", v.replace(",", ""))
            return cleaned or None
        return v

    @field_validator("review_count", mode="before")
    @classmethod
    def _int_text(cls, v: Any) -> Any:
        if isinstance(v, str):
            cleaned = re.sub(r"[^0-9.\-]", "", v.replace(",", ""))
            if not cleaned:
                return None
            try:
                return int(float(cleaned))
            except ValueError:
                return v
        if isinstance(v, float):
            return int(v)
        return v

    @field_validator("contact_email")
    @classmethod
    def _email_shape(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        v = v.lower()
        if not _EMAIL.match(v):
            raise ValueError("not a valid email address")
        return v


TARGET_FIELDS = set(ImportRow.model_fields) - {"raw_attributes"}


def _norm_header(h: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(h).strip().lower()).strip("_")


def parse_upload(filename: str, content: bytes) -> list[dict[str, Any]]:
    name = filename.lower()
    if name.endswith(".csv"):
        df = pd.read_csv(io.BytesIO(content), dtype=str, keep_default_na=False, encoding_errors="replace")
        return df.to_dict("records")
    if name.endswith(".json"):
        data = json.loads(content.decode("utf-8-sig"))
        if isinstance(data, dict):
            for key in ("records", "data", "items", "results", "entities"):
                if isinstance(data.get(key), list):
                    data = data[key]
                    break
            else:
                data = [data]
        if not isinstance(data, list) or not all(isinstance(r, dict) for r in data):
            raise ValueError("JSON must be an array of objects (or an object holding one under 'records'/'data'/'items').")
        return data
    raise ValueError("Unsupported file type. Upload a .csv or .json file.")


def build_column_map(columns: list[str], override: Optional[dict[str, str]]) -> dict[str, str]:
    """file header -> target field. Unmapped headers are preserved in raw_attributes."""
    mapping: dict[str, str] = {}
    override = override or {}
    for col in columns:
        if col in override:
            target = override[col]
            if target in TARGET_FIELDS:
                mapping[col] = target
            continue  # explicit "" / unknown target => keep as raw attribute
        norm = _norm_header(col)
        target = norm if norm in TARGET_FIELDS else ALIASES.get(norm)
        if target and target not in mapping.values():
            mapping[col] = target
    return mapping


async def run_import(
    db: AsyncSession,
    *,
    user_id: uuid.UUID,
    filename: str,
    records: list[dict[str, Any]],
    override: Optional[dict[str, str]],
    dry_run: bool,
) -> ImportReport:
    columns: list[str] = []
    for r in records[:500]:
        for k in r:
            if k not in columns:
                columns.append(k)
    mapping = build_column_map(columns, override)

    valid: list[dict[str, Any]] = []
    error_rows: list[ImportRowError] = []
    error_count = 0
    seen: set[str] = set()
    in_file_dupes = 0

    for i, rec in enumerate(records, start=1):
        shaped: dict[str, Any] = {}
        extras: dict[str, Any] = {}
        for key, value in rec.items():
            target = mapping.get(key)
            if target:
                shaped[target] = value
            elif value not in (None, ""):
                extras[str(key)] = value
        shaped["raw_attributes"] = extras
        try:
            row = ImportRow.model_validate(shaped)
        except ValidationError as exc:
            error_count += 1
            if len(error_rows) < 100:
                error_rows.append(ImportRowError(
                    row=i, errors=[f"{'.'.join(map(str, e['loc'])) or 'row'}: {e['msg']}" for e in exc.errors()]))
            continue
        data = row.model_dump()
        digest = compute_content_hash(data["title"], data["source_url"], data["website_url"], data["city"], data["postal_code"])
        if digest in seen:
            in_file_dupes += 1
            continue
        seen.add(digest)
        data["content_hash"] = digest
        data["data_quality_score"] = quality_score(data)
        valid.append(data)

    # ---- skip rows already stored for this user ----
    existing: set[str] = set()
    hashes = [r["content_hash"] for r in valid]
    for start in range(0, len(hashes), 5000):
        chunk = hashes[start:start + 5000]
        found = await db.scalars(select(E.content_hash).where(E.user_id == user_id, E.content_hash.in_(chunk)))
        existing.update(found.all())
    fresh = [r for r in valid if r["content_hash"] not in existing]
    skipped = in_file_dupes + (len(valid) - len(fresh))

    inserted = 0
    if dry_run:
        inserted = len(fresh)
    else:
        now = datetime.now(timezone.utc)
        for start in range(0, len(fresh), 400):
            batch = [
                {**r, "id": uuid.uuid4(), "user_id": user_id, "job_id": None, "scraped_at": now, "is_imported": True}
                for r in fresh[start:start + 400]
            ]
            stmt = (pg_insert(E).values(batch)
                    .on_conflict_do_nothing(index_elements=["user_id", "content_hash"]).returning(E.id))
            inserted += len((await db.execute(stmt)).all())
        await db.commit()
        skipped += len(fresh) - inserted  # lost a race with another import

    return ImportReport(
        filename=filename, dry_run=dry_run, total_rows=len(records), inserted=inserted, skipped=skipped,
        errors=error_count, mapped_columns=mapping,
        unmapped_columns=[c for c in columns if c not in mapping], error_rows=error_rows,
    )
