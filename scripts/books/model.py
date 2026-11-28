"""The Book data transfer object shared by both Goodreads shelves."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True, kw_only=True)
class Book:
    title: str
    author: str
    slug: str
    goodreads_url: str
    book_id: str
    isbn: str
    image_url: str | None = None
    rating: str = ""
    date_read: str = ""
    date_added: str | None = None
    tags: tuple[str, ...] = ()
