"""Turn a raw scraped dict into a normalised, ML-ready row (or None if filtered out)."""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from models.utils import compute_content_hash, normalize_url, quality_score

CURRENCY_SYMBOLS = {"£": "GBP", "$": "USD", "€": "EUR", "₹": "INR", "¥": "JPY", "₩": "KRW", "A$": "AUD", "C$": "CAD"}
CORE_FIELDS = [
    "title", "category", "sub_category", "country", "state", "city", "postal_code", "latitude", "longitude",
    "rating", "review_count", "price_numeric", "currency", "contact_email", "contact_phone", "website_url", "source_url",
]
_EMAIL = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
_NUM = re.compile(r"-?\d[\d,]*\.?\d*")
_DATE_WINDOW = {"24h": timedelta(hours=24), "7d": timedelta(days=7), "30d": timedelta(days=30)}


def _text(v: Any, limit: int) -> Optional[str]:
    if v is None:
        return None
    s = re.sub(r"\s+", " ", str(v)).strip()
    return s[:limit] if s else None


def _num(v: Any) -> Optional[float]:
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    m = _NUM.search(str(v))
    if not m:
        return None
    try:
        return float(m.group().replace(",", ""))
    except ValueError:
        return None


def _currency(raw_price: Any, explicit: Any) -> Optional[str]:
    if explicit:
        return str(explicit).strip().upper()[:8]
    s = str(raw_price or "")
    for sym in sorted(CURRENCY_SYMBOLS, key=len, reverse=True):
        if sym in s:
            return CURRENCY_SYMBOLS[sym]
    m = re.search(r"\b([A-Z]{3})\b", s)
    return m.group(1) if m else None


def _phone(v: Any) -> Optional[str]:
    if not v:
        return None
    s = str(v).strip()
    digits = re.sub(r"\D", "", s)
    if not 7 <= len(digits) <= 15:
        return None
    return ("+" if s.startswith("+") else "") + digits


def clean_record(raw: dict[str, Any], job_location: dict, job_category: dict, extra: dict) -> Optional[dict[str, Any]]:
    """Returns a dict ready for insertion, or None when the record fails a user-defined filter."""
    title = _text(raw.get("title"), 512)
    if not title:
        return None

    price = _num(raw.get("price"))
    if price is None:
        price = _num(raw.get("price_numeric"))
    rating = _num(raw.get("rating"))
    lat, lon = _num(raw.get("latitude")), _num(raw.get("longitude"))
    if lat is not None and not -90 <= lat <= 90:
        lat = None
    if lat is None or lon is None or not -180 <= lon <= 180:
        lat = lon = None

    email = None
    if raw.get("contact_email"):
        m = _EMAIL.search(str(raw["contact_email"]))
        email = m.group().lower() if m else None
    reviews = _num(raw.get("review_count"))

    row: dict[str, Any] = {
        "title": title,
        "category": _text(raw.get("category") or job_category.get("category"), 255),
        "sub_category": _text(raw.get("sub_category") or job_category.get("sub_category"), 255),
        "country": _text(raw.get("country") or job_location.get("country"), 100),
        "state": _text(raw.get("state") or job_location.get("state"), 100),
        "city": _text(raw.get("city") or job_location.get("city"), 150),
        "postal_code": _text(raw.get("postal_code") or job_location.get("postal_code"), 32),
        "latitude": lat,
        "longitude": lon,
        "rating": rating,
        "review_count": int(reviews) if reviews is not None else None,
        "price_numeric": round(price, 2) if price is not None else None,
        "currency": _currency(raw.get("price"), raw.get("currency")),
        "contact_email": email,
        "contact_phone": _phone(raw.get("contact_phone")),
        "website_url": normalize_url(raw.get("website_url")),
        "source_url": normalize_url(raw.get("source_url")),
    }

    # ---- user-defined filters ----
    haystack = " ".join(str(v) for v in [title, row["category"], raw.get("description"), raw.get("keywords")] if v).lower()
    include = [k.lower() for k in job_category.get("keywords") or [] if k.strip()]
    exclude = [k.lower() for k in job_category.get("exclude_keywords") or [] if k.strip()]
    if include and not any(k in haystack for k in include):
        return None
    if any(k in haystack for k in exclude):
        return None
    if extra.get("min_rating") is not None and (rating is None or rating < extra["min_rating"]):
        return None
    if extra.get("min_price") is not None and (price is None or price < extra["min_price"]):
        return None
    if extra.get("max_price") is not None and (price is None or price > extra["max_price"]):
        return None
    window = _DATE_WINDOW.get(extra.get("date_posted") or "any")
    posted = raw.get("posted_at")
    if window and isinstance(posted, datetime):
        if posted.tzinfo is None:
            posted = posted.replace(tzinfo=timezone.utc)
        if datetime.now(timezone.utc) - posted > window:
            return None

    # ---- everything we didn't model goes to raw_attributes ----
    known = set(CORE_FIELDS) | {"price", "posted_at"}
    attrs = {k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in raw.items()
             if k not in known and v not in (None, "")}
    if isinstance(posted, datetime):
        attrs["posted_at"] = posted.isoformat()
    for k, v in (extra.get("filters") or {}).items():
        attrs.setdefault(f"filter_{k}", v)
    row["raw_attributes"] = attrs

    row["content_hash"] = compute_content_hash(
        row["title"], row["source_url"], row["website_url"], row["city"], row["postal_code"]
    )
    row["data_quality_score"] = quality_score(row)
    return row
