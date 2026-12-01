"""Build downloadable CSV / JSON / XLSX / Parquet bytes from entity rows via pandas + pyarrow."""
from __future__ import annotations

import io
import json
from typing import Any, Sequence

import pandas as pd

from models import ScrapedEntity

EXPORT_COLUMNS = [
    "id", "job_id", "user_id", "title", "category", "sub_category", "country", "state", "city", "postal_code",
    "latitude", "longitude", "rating", "review_count", "price_numeric", "currency", "contact_email",
    "contact_phone", "website_url", "source_url", "raw_attributes", "content_hash", "data_quality_score",
    "scraped_at", "is_imported",
]

FORMATS = {
    "csv": ("text/csv", "csv"),
    "json": ("application/json", "json"),
    "xlsx": ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "xlsx"),
    "parquet": ("application/vnd.apache.parquet", "parquet"),
}


def to_dataframe(rows: Sequence[ScrapedEntity]) -> pd.DataFrame:
    def record(e: ScrapedEntity) -> dict[str, Any]:
        d = {c: getattr(e, c) for c in EXPORT_COLUMNS}
        d["id"] = str(e.id)
        d["user_id"] = str(e.user_id)
        d["job_id"] = str(e.job_id) if e.job_id else None
        d["price_numeric"] = float(e.price_numeric) if e.price_numeric is not None else None
        return d

    return pd.DataFrame([record(r) for r in rows], columns=EXPORT_COLUMNS)


def render(df: pd.DataFrame, fmt: str) -> bytes:
    buf = io.BytesIO()
    if fmt == "json":
        # Keep raw_attributes as real nested objects.
        return df.to_json(orient="records", date_format="iso", force_ascii=False, indent=1).encode("utf-8")

    df = df.copy()
    # Flat formats can't hold dicts reliably (and Parquet can't infer a schema for ragged dicts).
    df["raw_attributes"] = df["raw_attributes"].map(lambda d: json.dumps(d or {}, ensure_ascii=False))

    if fmt == "csv":
        df.to_csv(buf, index=False)
    elif fmt == "xlsx":
        df["scraped_at"] = pd.to_datetime(df["scraped_at"], utc=True).dt.tz_localize(None)  # Excel has no tz support
        df.to_excel(buf, index=False, engine="openpyxl", sheet_name="entities")
    elif fmt == "parquet":
        df["scraped_at"] = pd.to_datetime(df["scraped_at"], utc=True)
        df.to_parquet(buf, index=False, engine="pyarrow", compression="snappy")
    else:
        raise ValueError(f"Unsupported format: {fmt}")
    return buf.getvalue()
