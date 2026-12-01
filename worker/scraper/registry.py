from .base import BaseScraper
from .sources.books_toscrape import BooksToScrape
from .sources.generic_directory import GenericDirectory
from .sources.google_places import GooglePlaces

REGISTRY: dict[str, type[BaseScraper]] = {
    BooksToScrape.name: BooksToScrape,
    GenericDirectory.name: GenericDirectory,
    GooglePlaces.name: GooglePlaces,
}


def get_scraper_class(name: str) -> type[BaseScraper]:
    try:
        return REGISTRY[name]
    except KeyError:
        raise ValueError(f"Unknown scraper source '{name}'")