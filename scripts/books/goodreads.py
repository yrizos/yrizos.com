"""Goodreads feed parsing and cover-image lookup."""

import re
from collections.abc import Collection, Mapping
from datetime import datetime
from typing import Any

import feedparser
import requests

from .model import Book

FEED_URL = (
    "https://www.goodreads.com/review/list_rss/68793210"
    "?key=Q5sTrEOdYsUhUSrXK0J7wg9adkkcAuTFlIKN8-TetPnEWK2-&shelf={shelf}"
)
LOOKUP_TIMEOUT = 5
IMAGE_REFERERS = {
    "goodreads.com": "https://www.goodreads.com/",
    "gr-assets.com": "https://www.goodreads.com/",
}


def slugify(text: str) -> str:
    """Convert text to a filesystem-friendly slug."""
    slug = re.sub(r"[^\w\s-]", "", text.lower())
    return re.sub(r"[-\s]+", "-", slug).strip("-")


def clean_goodreads_url(url: str) -> str:
    """Strip Goodreads' RSS tracking query params from a URL."""
    return url.replace("?utm_medium=api&utm_source=rss", "").replace(
        "&utm_medium=api&utm_source=rss", ""
    )


def parse_goodreads_date(raw: str) -> str | None:
    """Parse a Goodreads RSS date into YYYY-MM-DD, or None if unparseable."""
    try:
        return datetime.strptime(raw, "%a, %d %b %Y %H:%M:%S %z").strftime("%Y-%m-%d")
    except ValueError:
        return None


def parse_entry(entry: Mapping[str, Any]) -> Book:
    """Build a Book from a Goodreads feed entry, filling every field any shelf uses."""

    def text(key: str) -> str:
        return entry.get(key, "").strip()

    title = text("title")
    author = text("author_name")

    # user_read_at is when it was read; user_date_added is when it joined the shelf.
    read_at = text("user_read_at")

    image_url = entry.get("book_large_image_url", "") or entry.get("book_image_url", "")
    shelves = str(entry.get("user_shelves", "")).split(",")

    return Book(
        title=title,
        author=author,
        slug=slugify(f"{title}-{author}"),
        goodreads_url=clean_goodreads_url(text("link")),
        book_id=text("book_id"),
        isbn=text("isbn"),
        image_url=image_url.strip() if image_url else None,
        rating=text("user_rating"),
        date_read=parse_goodreads_date(read_at) or read_at,
        date_added=parse_goodreads_date(text("user_date_added")),
        tags=tuple(
            tag.strip()
            for tag in shelves
            if tag.strip() and tag.strip().lower() != "favorites"
        ),
    )


def fetch_books(feed_url: str, skip_ids: Collection[str]) -> list[Book]:
    """Fetch a shelf's books from its RSS feed, leaving out the skipped book ids."""
    feed = feedparser.parse(feed_url)
    if feed.bozo:
        print(f"Error parsing RSS feed: {feed.bozo_exception}")
        return []
    return [
        parse_entry(entry)
        for entry in feed.entries
        if entry.get("book_id", "").strip() not in skip_ids
    ]


def _google_books_cover(query: str) -> str | None:
    """Query Google Books and return the best cover image URL, if any."""
    try:
        response = requests.get(
            f"https://www.googleapis.com/books/v1/volumes?q={query}",
            timeout=LOOKUP_TIMEOUT,
        )
        if response.status_code != 200:
            return None
        items = response.json().get("items") or []
    except (requests.RequestException, ValueError):
        return None
    if not items:
        return None
    links = items[0].get("volumeInfo", {}).get("imageLinks", {})
    return links.get("extraLarge") or links.get("large")


def _isbn_cover(isbn: str) -> str | None:
    """Return the Open Library cover URL for an ISBN if it actually resolves."""
    url = f"https://covers.openlibrary.org/b/isbn/{isbn}-L.jpg"
    try:
        response = requests.head(url, timeout=LOOKUP_TIMEOUT)
    except requests.RequestException:
        return None
    return url if response.status_code == 200 else None


def _open_library_cover(query: str) -> str | None:
    """Search Open Library by title and author and return a cover URL, if any."""
    try:
        response = requests.get(
            f"https://openlibrary.org/search.json?q={query}&limit=1",
            timeout=LOOKUP_TIMEOUT,
        )
        if response.status_code != 200:
            return None
        docs = response.json().get("docs") or []
    except (requests.RequestException, ValueError):
        return None
    cover_id = docs[0].get("cover_i") if docs else None
    return f"https://covers.openlibrary.org/b/id/{cover_id}-L.jpg" if cover_id else None


def find_cover_url(isbn: str, title: str, author: str) -> str | None:
    """Look for a cover by ISBN, then by title and author, on Open Library and Google Books."""
    isbn = isbn.strip()
    if len(isbn) >= 10:
        cover = _isbn_cover(isbn) or _google_books_cover(f"isbn:{isbn}")
        if cover:
            return cover

    if title:
        query = (f"{title} {author}" if author else title).replace(" ", "+")
        return _google_books_cover(query) or _open_library_cover(query)
    return None
