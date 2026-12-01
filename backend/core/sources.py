"""Scraper sources the UI may choose from. Must match worker/scraper/registry.py."""
SOURCES = [
    {
        "id": "books_toscrape",
        "label": "Books to Scrape (demo catalogue, static HTML)",
        "description": "Public scraping sandbox. Category = book genre. Depth 2 also visits each product page.",
    },
    {
        "id": "generic_directory",
        "label": "Generic directory (your CSS selectors)",
        "description": "Point it at any listing page you are allowed to scrape; provide a start URL and CSS selectors under Advanced.",
    },
    {
        "id": "google_places",
        "label": "Google Maps (Places API)",
        "description": "Businesses and places with coordinates, rating, phone and website. Needs GOOGLE_MAPS_API_KEY. Category/keywords + location become the search; each keyword runs its own search.",
    },
]
SOURCE_IDS = {s["id"] for s in SOURCES}
