"""Concrete example: https://books.toscrape.com (a public sandbox built for scraping practice)."""
from __future__ import annotations

import logging
from typing import Any, Iterator
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from ..base import BaseScraper, ScraperError

log = logging.getLogger(__name__)
BASE = "https://books.toscrape.com/"
RATINGS = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}


class BooksToScrape(BaseScraper):
    name = "books_toscrape"

    def _start_url(self) -> str:
        if self.extra.get("start_url"):
            return self.extra["start_url"]
        wanted = (self.category.get("category") or "").strip().lower()
        if not wanted:
            return BASE + "index.html"
        soup = BeautifulSoup(self.fetcher.get(BASE + "index.html"), "lxml")
        links = {a.get_text(strip=True).lower(): a["href"] for a in soup.select("div.side_categories ul ul a")}
        if wanted in links:
            return urljoin(BASE, links[wanted])
        partial = [h for name, h in links.items() if wanted in name]
        if partial:
            return urljoin(BASE, partial[0])
        raise ScraperError(f"Category '{wanted}' not found. Available: {', '.join(sorted(links))}")

    def crawl(self) -> Iterator[dict[str, Any]]:
        url = self._start_url()
        while url and self.pages_done < self.max_pages:
            soup = BeautifulSoup(self.fetcher.get(url), "lxml")
            header = soup.select_one("div.page-header h1")
            page_category = header.get_text(strip=True) if header else None
            if page_category and page_category.lower() == "all products":
                page_category = None

            for art in soup.select("article.product_pod"):
                a = art.select_one("h3 a")
                if a is None:
                    continue
                href = urljoin(url, a["href"])
                stars = next((RATINGS[c] for c in art.select_one("p.star-rating")["class"] if c in RATINGS), None) \
                    if art.select_one("p.star-rating") else None
                record: dict[str, Any] = {
                    "title": a.get("title") or a.get_text(strip=True),
                    "price": (art.select_one("p.price_color") or {}).get_text(strip=True) if art.select_one("p.price_color") else None,
                    "rating": stars,
                    "category": page_category,
                    "source_url": href,
                    "availability": art.select_one("p.availability").get_text(strip=True) if art.select_one("p.availability") else None,
                }
                if self.depth >= 2:
                    record.update(self._detail(href))
                yield record

            self.page_done()
            nxt = soup.select_one("li.next a")
            url = urljoin(url, nxt["href"]) if nxt else None

    def _detail(self, href: str) -> dict[str, Any]:
        soup = BeautifulSoup(self.fetcher.get(href), "lxml")
        table = {th.get_text(strip=True): td.get_text(strip=True) for th, td in
                 ((r.th, r.td) for r in soup.select("table.table-striped tr")) if th and td}
        crumbs = soup.select("ul.breadcrumb li a")
        desc = soup.select_one("#product_description ~ p")
        return {
            "category": crumbs[-1].get_text(strip=True) if len(crumbs) >= 3 else None,
            "review_count": table.get("Number of reviews"),
            "upc": table.get("UPC"),
            "product_type": table.get("Product Type"),
            "price_excl_tax": table.get("Price (excl. tax)"),
            "tax": table.get("Tax"),
            "description": desc.get_text(strip=True) if desc else None,
        }
