"""Google Places API (New) - Text Search. Requires GOOGLE_MAPS_API_KEY in .env."""
from __future__ import annotations

import os
import time
from typing import Any, Iterator

import httpx

from ..base import BaseScraper, ScraperError

URL = "https://places.googleapis.com/v1/places:searchText"
FIELDS = ",".join([
    "places.id", "places.displayName", "places.formattedAddress", "places.addressComponents",
    "places.location", "places.rating", "places.userRatingCount", "places.internationalPhoneNumber",
    "places.websiteUri", "places.googleMapsUri", "places.primaryTypeDisplayName", "places.types",
    "places.priceLevel", "places.businessStatus", "nextPageToken",
])


def _component(components: list[dict], *types: str) -> str | None:
    for c in components:
        if any(t in c.get("types", []) for t in types):
            return c.get("longText")
    return None


class GooglePlaces(BaseScraper):
    name = "google_places"

    def _post(self, client: httpx.Client, key: str, body: dict) -> dict:
        headers = {"X-Goog-Api-Key": key, "X-Goog-FieldMask": FIELDS, "Content-Type": "application/json"}
        for attempt in range(5):
            self.fetcher._throttle(URL)
            try:
                r = client.post(URL, json=body, headers=headers)
            except httpx.TransportError:
                time.sleep(2 ** attempt)
                continue
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(min(60, 2 ** attempt))
                continue
            if r.status_code >= 400:
                try:
                    msg = r.json()["error"]["message"]
                except Exception:
                    msg = r.text[:300]
                hint = " Check the key, that 'Places API (New)' is enabled, and billing is on." if r.status_code in (400, 403) else ""
                raise ScraperError(f"Google Places error {r.status_code}: {msg}.{hint}")
            return r.json()
        raise ScraperError("Google Places kept failing after 5 attempts (rate limit or network).")

    def crawl(self) -> Iterator[dict[str, Any]]:
        key = (self.secrets.get("google_maps_api_key") or "").strip()
        if not key:
            raise ScraperError("No Google Maps API key on your account. Add one under Settings, then run the job again.")

        loc, cat = self.location, self.category
        where = ", ".join(p for p in [loc.get("city"), loc.get("state"), loc.get("postal_code"), loc.get("country")] if p)
        base = " ".join(p for p in [cat.get("category"), cat.get("sub_category")] if p)
        terms = [k for k in (cat.get("keywords") or []) if k.strip()] or [""]
        if not base and terms == [""]:
            raise ScraperError("Enter a category or at least one keyword (for example 'dentist').")

        # Optional geo bias: put {"latitude": 21.1458, "longitude": 79.0882} in Custom filters and set a radius.
        flt = self.extra.get("filters") or {}
        bias = None
        if loc.get("radius_km") and "latitude" in flt and "longitude" in flt:
            bias = {"circle": {"center": {"latitude": float(flt["latitude"]), "longitude": float(flt["longitude"])},
                               "radius": min(50000.0, float(loc["radius_km"]) * 1000)}}

        seen: set[str] = set()
        with httpx.Client(timeout=30) as client:
            for term in terms:
                query = " ".join(p for p in [term, base] if p) + (f" in {where}" if where else "")
                token = None
                while self.pages_done < self.max_pages:
                    body: dict[str, Any] = {"textQuery": query, "pageSize": 20}
                    if token:
                        body["pageToken"] = token
                    if bias:
                        body["locationBias"] = bias
                    if self.extra.get("min_rating") is not None:
                        body["minRating"] = min(5.0, float(self.extra["min_rating"]))
                    data = self._post(client, key, body)
                    for p in data.get("places", []):
                        if p["id"] in seen:
                            continue
                        seen.add(p["id"])
                        comps = p.get("addressComponents", [])
                        yield {
                            "title": (p.get("displayName") or {}).get("text"),
                            "category": (p.get("primaryTypeDisplayName") or {}).get("text"),
                            "country": _component(comps, "country"),
                            "state": _component(comps, "administrative_area_level_1"),
                            "city": _component(comps, "locality", "postal_town", "administrative_area_level_2"),
                            "postal_code": _component(comps, "postal_code"),
                            "latitude": (p.get("location") or {}).get("latitude"),
                            "longitude": (p.get("location") or {}).get("longitude"),
                            "rating": p.get("rating"),
                            "review_count": p.get("userRatingCount"),
                            "contact_phone": p.get("internationalPhoneNumber"),
                            "website_url": p.get("websiteUri"),
                            "source_url": p.get("googleMapsUri"),
                            "keywords": term,  # lets the keyword filter match what Google matched
                            "place_id": p["id"],
                            "formatted_address": p.get("formattedAddress"),
                            "types": p.get("types"),
                            "price_level": p.get("priceLevel"),
                            "business_status": p.get("businessStatus"),
                        }
                    self.page_done()
                    token = data.get("nextPageToken")
                    if not token:
                        break