"""Pure helpers shared by the API (imports/edits) and the scraper worker.

Keep this module free of framework imports: the worker image copies it verbatim.
"""
from __future__ import annotations

import hashlib
import re
from typing import Any, Mapping, Optional
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

# Weights express how much each field contributes to the 0..1 completeness score.
QUALITY_WEIGHTS: dict[str, float] = {
    "title": 2.0,
    "category": 1.0,
    "sub_category": 0.5,
    "country": 1.0,
    "state": 0.5,
    "city": 1.0,
    "postal_code": 0.5,
    "latitude": 1.0,
    "longitude": 1.0,
    "rating": 1.0,
    "review_count": 0.5,
    "price_numeric": 1.0,
    "currency": 0.5,
    "contact_email": 1.0,
    "contact_phone": 1.0,
    "website_url": 1.0,
    "source_url": 0.5,
}

_TRACKING_PARAMS = {"gclid", "fbclid", "ref", "mc_cid", "mc_eid"}


def normalize_url(url: Optional[str]) -> Optional[str]:
    """Lower-case host, drop fragments + tracking params, sort the query, trim trailing slash."""
    if not url:
        return None
    url = url.strip()
    if not url:
        return None
    if "://" not in url:
        url = "https://" + url
    parts = urlsplit(url)
    query = sorted(
        (k, v)
        for k, v in parse_qsl(parts.query, keep_blank_values=True)
        if not k.lower().startswith("utm_") and k.lower() not in _TRACKING_PARAMS
    )
    path = parts.path.rstrip("/") or ""
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), path, urlencode(query), ""))


def _norm_text(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip().lower()


def compute_content_hash(
    title: Optional[str],
    source_url: Optional[str] = None,
    website_url: Optional[str] = None,
    city: Optional[str] = None,
    postal_code: Optional[str] = None,
) -> str:
    """Stable SHA-256 identity of a record: title + canonical URL + coarse location."""
    url = normalize_url(source_url) or normalize_url(website_url) or ""
    payload = "|".join([_norm_text(title), url, _norm_text(city), _norm_text(postal_code)])
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def quality_score(fields: Mapping[str, Any]) -> float:
    """Weighted share of populated fields, rounded to 3 dp (0.0 - 1.0)."""
    total = sum(QUALITY_WEIGHTS.values())
    got = 0.0
    for name, weight in QUALITY_WEIGHTS.items():
        value = fields.get(name)
        if value is None:
            continue
        if isinstance(value, str) and not value.strip():
            continue
        got += weight
    return round(got / total, 3)
