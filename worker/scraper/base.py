from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import Any, Iterator

from .cleaner import clean_record
from .http import Fetcher

log = logging.getLogger(__name__)


class ScraperError(RuntimeError):
    """A user-actionable failure (bad selector, unknown category...). Shown in the job's error log."""


class BaseScraper(ABC):
    """Pluggable scraper. Subclasses implement `crawl()` and yield raw dicts; this class cleans/filters/limits them."""

    name: str = ""

     def __init__(self, location: dict, category: dict, extra: dict, fetcher: Fetcher, secrets: dict | None = None):
        self.location, self.category, self.extra, self.fetcher = location, category, extra, fetcher
        self.secrets = secrets or {}
        self.max_results = int(extra.get("max_results", 100))
        self.max_pages = int(extra.get("max_pages", 5))
        self.depth = int(extra.get("depth", 1))
        self.pages_done = 0
        self.found = 0

    @abstractmethod
    def crawl(self) -> Iterator[dict[str, Any]]:
        """Yield raw records. Must call `self.page_done()` after each listing page and respect `self.max_pages`."""

    def page_done(self) -> None:
        self.pages_done += 1

    def progress_pct(self) -> int:
        by_results = self.found / self.max_results if self.max_results else 0
        by_pages = self.pages_done / self.max_pages if self.max_pages else 0
        return min(99, int(max(by_results, by_pages) * 100))

    def run(self) -> Iterator[dict[str, Any]]:
        for raw in self.crawl():
            row = clean_record(raw, self.location, self.category, self.extra)
            if row is None:
                continue
            self.found += 1
            yield row
            if self.found >= self.max_results:
                return
