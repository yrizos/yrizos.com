"""Re-render the committed book files and require them to match byte for byte.

This guards the front matter format: a change to the field order, quoting or
optional fields would rewrite every book file on the next sync.
"""

import tomllib
from pathlib import Path

import pytest

from scripts.books.model import Book
from scripts.books.shelves import CURRENTLY_READING, FAVORITES, Shelf
from scripts.common import render_front_matter

BOOKS = Path(__file__).parents[2] / "blog/content/books"


def front_matter(text: str) -> dict[str, object]:
    return tomllib.loads(text.split("+++")[1])


def render(shelf: Shelf, data: dict[str, object]) -> str:
    book = Book(
        title=data["title"],
        author=data["author"],
        slug="",
        goodreads_url=data["goodreads_url"],
        book_id=data["book_id"],
        isbn=data["isbn"],
        rating=data.get("rating", ""),
        date_read=data.get("date_read", ""),
        date_added=data.get("date"),
        tags=tuple(data.get("tags", ())),
    )
    return render_front_matter(shelf.fields(book, data["image"])) + "\n"


@pytest.mark.parametrize(
    "path", sorted((BOOKS / "recommendations").glob("*.md")), ids=lambda p: p.stem
)
def test_favorite_files_render_unchanged(path: Path) -> None:
    text = path.read_text(encoding="utf-8")

    assert render(FAVORITES, front_matter(text)) == text


@pytest.mark.parametrize(
    "path", sorted((BOOKS / "currently-reading").glob("*.md")), ids=lambda p: p.stem
)
def test_currently_reading_files_render_unchanged(path: Path) -> None:
    text = path.read_text(encoding="utf-8")

    assert render(CURRENTLY_READING, front_matter(text)) == text
