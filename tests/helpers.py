"""Fakes and builders shared by the tests."""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from types import SimpleNamespace

import requests

from scripts.books.model import Book
from scripts.posts.model import BlogPost


@dataclass
class FakeResponse:
    """Stands in for requests.Response."""

    status_code: int = 200
    payload: object = None
    text: str = ""
    content: bytes = b""

    def json(self) -> object:
        if isinstance(self.payload, Exception):
            raise self.payload
        return self.payload

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise requests.HTTPError(f"HTTP {self.status_code}")


def feed_result(
    *entries: Mapping[str, object], bozo: bool = False, error: str = "bad feed"
) -> SimpleNamespace:
    """Stands in for what feedparser.parse returns."""
    return SimpleNamespace(
        bozo=bozo, bozo_exception=Exception(error), entries=list(entries)
    )


def make_post(**overrides: object) -> BlogPost:
    fields: dict[str, object] = {
        "title": "Example",
        "slug": "example",
        "date": datetime(2024, 1, 2, tzinfo=UTC),
        "original_url": "https://example.com/post",
        "markdown_body": "body",
    }
    return BlogPost(**(fields | overrides))


def make_book(**overrides: object) -> Book:
    fields: dict[str, object] = {
        "title": "The Pragmatic Programmer",
        "author": "Andrew Hunt",
        "slug": "the-pragmatic-programmer-andrew-hunt",
        "goodreads_url": "https://www.goodreads.com/book/show/123",
        "book_id": "123",
        "isbn": "9780201616224",
        "image_url": "https://example.com/book.jpg",
        "rating": "5",
        "date_read": "2024-01-02",
        "date_added": "2024-01-03",
        "tags": ("software", "engineering"),
    }
    return Book(**(fields | overrides))
