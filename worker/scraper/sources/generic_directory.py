"""Selector-driven scraper for any paginated listing you are permitted to scrape.

extra_factors.start_url  - first listing page (required)
extra_factors.selectors  - {"item": "div.card", "title": "h2 a", "source_url": "h2 a@href",
                            "city": ".loc", "category": ".cat", "rating": ".stars@data-rating",
                            "price": ".price", "contact_phone": ".tel", "contact_email": "a.mail@href",
                            "website_url": "a.site@href", "next": "a.next@href"}
Use "css@attr" to read an attribute instead of the element's text.
"""
from __future__ import annotations

from typing import Any, Iterator, Optional
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

from ..base import BaseScraper, ScraperError

URL_FIELDS = {"source_url", "website_url"}


def _extract(el: Tag, spec: Optional[str]) -> Optional[str]:
    if not spec:
        return None
    sel, attr = (spec.rsplit("@", 1) + [None])[:2] if "@" in spec else (spec, None)
    node = el.select_one(sel) if sel else el
    if node is None:
        return None
    return node.get(attr) if attr else node.get_text(" ", strip=True)


class GenericDirectory(BaseScraper):
    name = "generic_directory"

    def crawl(self) -> Iterator[dict[str, Any]]:
        sel = self.extra.get("selectors") or {}
        url = self.extra.get("start_url")
        if not url or not sel.get("item") or not sel.get("title"):
            raise ScraperError("generic_directory needs a start URL and at least 'item' and 'title' selectors.")

        while url and self.pages_done < self.max_pages:
            soup = BeautifulSoup(self.fetcher.get(url), "lxml")
            items = soup.select(sel["item"])
            if not items and self.pages_done == 0:
                raise ScraperError(f"Selector '{sel['item']}' matched nothing on {url}. Try enabling JS rendering.")
            for el in items:
                rec: dict[str, Any] = {}
                for field, spec in sel.items():
                    if field in ("item", "next"):
                        continue
                    value = _extract(el, spec)
                    if value and field in URL_FIELDS:
                        value = urljoin(url, value)
                    if value and field == "contact_email" and value.startswith("mailto:"):
                        value = value[7:]
                    rec[field] = value
                rec.setdefault("source_url", url)
                yield rec
            self.page_done()
            nxt = _extract(soup, sel.get("next")) if sel.get("next") else None
            url = urljoin(url, nxt) if nxt else None
