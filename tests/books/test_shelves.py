import dataclasses
from collections import Counter
from collections.abc import Callable
from pathlib import Path

import pytest
import requests

from scripts.books import shelves
from scripts.books.goodreads import IMAGE_REFERERS
from scripts.books.model import Book
from scripts.books.shelves import CURRENTLY_READING, FAVORITES, Outcome, Shelf
from scripts.books.store import BookStore
from scripts.common import render_front_matter
from tests.helpers import make_book

SKIPPED_ID = "29630264"  # in both skip lists

type Requests = list[tuple[str, frozenset[str]]]
type Feed = Callable[..., Requests]


def test_the_shelves_read_their_own_feeds() -> None:
    assert FAVORITES.feed_url.endswith("&shelf=favorites")
    assert CURRENTLY_READING.feed_url.endswith("&shelf=currently-reading")


def test_the_skip_lists() -> None:
    assert len(FAVORITES.skip_ids) == 33
    assert len(CURRENTLY_READING.skip_ids) == 5
    assert CURRENTLY_READING.skip_ids < FAVORITES.skip_ids
    assert SKIPPED_ID in CURRENTLY_READING.skip_ids


def test_favorites_front_matter_lists_every_field() -> None:
    fields = FAVORITES.fields(make_book(), "images/books/recommendations/x.jpg")

    assert render_front_matter(fields) == (
        "+++\n"
        'title = "The Pragmatic Programmer"\n'
        'author = "Andrew Hunt"\n'
        "draft = false\n"
        'goodreads_url = "https://www.goodreads.com/book/show/123"\n'
        'book_id = "123"\n'
        'isbn = "9780201616224"\n'
        'rating = "5"\n'
        'image = "images/books/recommendations/x.jpg"\n'
        'date_read = "2024-01-02"\n'
        'tags = ["software", "engineering"]\n'
        "+++"
    )


def test_favorites_front_matter_leaves_out_empty_dates_and_tags() -> None:
    fields = FAVORITES.fields(make_book(date_read="", tags=()), "x.jpg")

    assert "date_read" not in fields
    assert "tags" not in fields


def test_reading_front_matter_lists_every_field() -> None:
    fields = CURRENTLY_READING.fields(
        make_book(), "images/books/currently-reading/x.jpg"
    )

    assert render_front_matter(fields) == (
        "+++\n"
        'title = "The Pragmatic Programmer"\n'
        'author = "Andrew Hunt"\n'
        "draft = false\n"
        'goodreads_url = "https://www.goodreads.com/book/show/123"\n'
        'book_id = "123"\n'
        'isbn = "9780201616224"\n'
        'image = "images/books/currently-reading/x.jpg"\n'
        'date = "2024-01-03"\n'
        "+++"
    )


def test_reading_front_matter_leaves_out_a_missing_date() -> None:
    assert "date" not in CURRENTLY_READING.fields(make_book(date_added=None), "x.jpg")


def test_front_matter_keeps_non_ascii_text() -> None:
    fields = FAVORITES.fields(make_book(title='日本語 "quoted" \\ café'), "x.jpg")

    assert 'title = "日本語 \\"quoted\\" \\\\ café"' in render_front_matter(fields)


@pytest.fixture
def downloads(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Replace the cover download: it writes a file, and fails for URLs naming `fail`."""
    urls: list[str] = []

    def fake_download(
        url: str, destination: Path, referers: dict[str, str] | None = None
    ) -> None:
        assert referers == IMAGE_REFERERS
        urls.append(url)
        if "fail" in url:
            raise requests.ConnectionError("boom")
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(b"image:" + url.encode())

    monkeypatch.setattr(shelves, "download_image", fake_download)
    return urls


@pytest.fixture
def lookups(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Replace the cover lookup: it finds a cover unless the ISBN is empty."""
    isbns: list[str] = []

    def find_cover_url(isbn: str, title: str, author: str) -> str | None:
        isbns.append(isbn)
        return f"https://covers.example.com/{isbn}.png" if isbn else None

    monkeypatch.setattr(shelves, "find_cover_url", find_cover_url)
    return isbns


def shelf_in(tmp_path: Path, template: Shelf) -> Shelf:
    return dataclasses.replace(
        template, store=BookStore(tmp_path / "books", tmp_path / "images")
    )


@pytest.fixture
def favorites(tmp_path: Path) -> Shelf:
    return shelf_in(tmp_path, FAVORITES)


@pytest.fixture
def reading(tmp_path: Path) -> Shelf:
    return shelf_in(tmp_path, CURRENTLY_READING)


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def stored(shelf: Shelf, name: str, book_id: str, image: str | None = None) -> Path:
    """Add a book file (and its cover) the way an earlier sync would have."""
    lines = f'title = "Old"\nbook_id = "{book_id}"\n'
    if image:
        lines += f'image = "{shelf.image_prefix}/{image}"\n'
        (shelf.store.images_dir).mkdir(parents=True, exist_ok=True)
        (shelf.store.images_dir / image).write_bytes(b"old cover")
    return write(shelf.store.books_dir / f"{name}.md", f"+++\n{lines}+++\n")


FAVORITE_FILE = (
    "+++\n"
    'title = "The Pragmatic Programmer"\n'
    'author = "Andrew Hunt"\n'
    "draft = false\n"
    'goodreads_url = "https://www.goodreads.com/book/show/123"\n'
    'book_id = "123"\n'
    'isbn = "9780201616224"\n'
    'rating = "5"\n'
    'image = "images/books/recommendations/the-pragmatic-programmer-andrew-hunt.jpg"\n'
    'date_read = "2024-01-02"\n'
    'tags = ["software", "engineering"]\n'
    "+++\n"
)


def test_process_book_creates_the_file_and_downloads_the_cover(
    favorites: Shelf, downloads: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    outcome = shelves.process_book(favorites, make_book())

    books = favorites.store.books_dir
    assert outcome is Outcome.CREATED
    assert (books / "the-pragmatic-programmer-andrew-hunt.md").read_text(
        encoding="utf-8"
    ) == FAVORITE_FILE
    cover = favorites.store.images_dir / "the-pragmatic-programmer-andrew-hunt.jpg"
    assert cover.read_bytes() == b"image:https://example.com/book.jpg"
    assert capsys.readouterr().out == "Created: The Pragmatic Programmer\n"


def test_process_book_updates_the_existing_file_in_place(
    favorites: Shelf, downloads: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    legacy = stored(favorites, "legacy-name", "123", "legacy.jpg")

    outcome = shelves.process_book(favorites, make_book())

    assert outcome is Outcome.UPDATED
    assert downloads == []
    assert [p.name for p in favorites.store.books_dir.iterdir()] == ["legacy-name.md"]
    text = legacy.read_text(encoding="utf-8")
    assert 'title = "The Pragmatic Programmer"' in text
    assert 'image = "images/books/recommendations/legacy.jpg"' in text
    assert capsys.readouterr().out == "Updated: The Pragmatic Programmer\n"


def test_process_book_downloads_a_cover_for_an_existing_file_without_one(
    favorites: Shelf, downloads: list[str]
) -> None:
    stored(favorites, "legacy-name", "123")

    assert shelves.process_book(favorites, make_book()) is Outcome.UPDATED
    assert downloads == ["https://example.com/book.jpg"]


def test_process_book_reuses_a_cover_already_on_disk(
    favorites: Shelf, downloads: list[str]
) -> None:
    cover = favorites.store.images_dir / "the-pragmatic-programmer-andrew-hunt.jpg"
    cover.parent.mkdir(parents=True)
    cover.write_bytes(b"cached")

    shelves.process_book(favorites, make_book())

    assert downloads == []
    assert cover.read_bytes() == b"cached"


def test_process_book_looks_up_a_cover_when_the_feed_has_none(
    favorites: Shelf, downloads: list[str], lookups: list[str]
) -> None:
    shelves.process_book(favorites, make_book(image_url=None, isbn="978"))

    assert lookups == ["978"]
    assert downloads == ["https://covers.example.com/978.png"]
    assert (
        favorites.store.images_dir / "the-pragmatic-programmer-andrew-hunt.png"
    ).exists()


def test_process_book_keeps_the_cover_extension_of_the_source_url(
    favorites: Shelf, downloads: list[str]
) -> None:
    shelves.process_book(favorites, make_book(image_url="https://example.com/a.webp"))

    assert (
        favorites.store.images_dir / "the-pragmatic-programmer-andrew-hunt.webp"
    ).exists()


def test_process_book_skips_a_book_without_a_cover(
    favorites: Shelf,
    downloads: list[str],
    lookups: list[str],
    capsys: pytest.CaptureFixture[str],
) -> None:
    outcome = shelves.process_book(favorites, make_book(image_url=None, isbn=""))

    assert outcome is Outcome.SKIPPED
    assert not favorites.store.books_dir.exists()
    assert (
        capsys.readouterr().out
        == "Skipping 'The Pragmatic Programmer' - no image available\n"
    )


def test_process_book_leaves_an_existing_file_alone_without_a_cover(
    favorites: Shelf,
    downloads: list[str],
    lookups: list[str],
    capsys: pytest.CaptureFixture[str],
) -> None:
    legacy = stored(favorites, "legacy-name", "123")
    before = legacy.read_text(encoding="utf-8")

    outcome = shelves.process_book(favorites, make_book(image_url=None, isbn=""))

    assert outcome is Outcome.SKIPPED
    assert legacy.read_text(encoding="utf-8") == before
    assert capsys.readouterr().out == (
        "Skipping update for 'The Pragmatic Programmer' - no image available\n"
    )


def test_process_book_skips_when_the_download_fails(
    favorites: Shelf, downloads: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    outcome = shelves.process_book(
        favorites, make_book(image_url="https://example.com/fail.png")
    )

    assert outcome is Outcome.SKIPPED
    assert not favorites.store.books_dir.exists()
    assert (
        "Failed to download image for 'The Pragmatic Programmer': boom"
        in capsys.readouterr().out
    )


def test_reading_process_book_always_overwrites_the_slug_file(
    reading: Shelf, downloads: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    other = stored(reading, "legacy-name", "123", "legacy.jpg")

    first = shelves.process_book(reading, make_book())
    second = shelves.process_book(reading, make_book(title="Changed"))

    assert (first, second) == (Outcome.CREATED, Outcome.CREATED)
    assert sorted(p.name for p in reading.store.books_dir.iterdir()) == [
        other.name,
        "the-pragmatic-programmer-andrew-hunt.md",
    ]
    text = (
        reading.store.books_dir / "the-pragmatic-programmer-andrew-hunt.md"
    ).read_text(encoding="utf-8")
    assert 'title = "Changed"' in text
    assert (
        'image = "images/books/currently-reading/the-pragmatic-programmer-andrew-hunt.jpg"'
        in text
    )
    assert "Saved: Changed" in capsys.readouterr().out


@pytest.fixture
def feed(monkeypatch: pytest.MonkeyPatch) -> Feed:
    """Serve `feed(*books)` from fetch_books, recording the request it was given."""
    requests_made: Requests = []

    def serve(*books: Book) -> Requests:
        def fetch_books(url: str, skip_ids: frozenset[str]) -> list[Book]:
            requests_made.append((url, skip_ids))
            return [book for book in books if book.book_id not in skip_ids]

        monkeypatch.setattr(shelves, "fetch_books", fetch_books)
        return requests_made

    return serve


def book(book_id: str, title: str, **overrides: object) -> Book:
    defaults: dict[str, object] = {
        "book_id": book_id,
        "title": title,
        "slug": title.lower().replace(" ", "-"),
        "image_url": f"https://example.com/{book_id}.png",
    }
    return make_book(**(defaults | overrides))


def names(directory: Path) -> list[str]:
    return sorted(p.name for p in directory.iterdir())


def test_sync_favorites_mirrors_the_feed(
    favorites: Shelf,
    downloads: list[str],
    lookups: list[str],
    feed: Feed,
    capsys: pytest.CaptureFixture[str],
) -> None:
    stored(favorites, "legacy-name", "200", "legacy.jpg")
    stored(favorites, "skipped", SKIPPED_ID, "skipped.jpg")
    stored(favorites, "gone", "999", "gone.jpg")
    stored(favorites, "dupe-a", "500", "shared.jpg")
    write(
        favorites.store.books_dir / "dupe-b.md",
        '+++\nbook_id = "500"\nimage = "images/books/recommendations/shared.jpg"\ntitle = "longer"\n+++\n',
    )
    requests_made = feed(
        book("100", "New One"),
        book("200", "Renamed Legacy"),
        book("300", "No Cover", image_url=None, isbn=""),
        book("400", "Fails", image_url="https://example.com/fail.png"),
        book("500", "Dupe Book"),
        book(SKIPPED_ID, "Skipped"),
    )

    counts = shelves.sync(favorites)

    assert requests_made == [(FAVORITES.feed_url, FAVORITES.skip_ids)]
    assert counts == Counter(
        {Outcome.CREATED: 1, Outcome.UPDATED: 2, Outcome.SKIPPED: 2}
    )
    assert names(favorites.store.books_dir) == [
        "dupe-b.md",
        "legacy-name.md",
        "new-one.md",
    ]
    assert names(favorites.store.images_dir) == [
        "legacy.jpg",
        "new-one.png",
        "shared.jpg",
    ]
    assert capsys.readouterr().out.splitlines() == [
        "Fetching favorite books from Goodreads...",
        "Removed: skipped",
        "Removed 1 books from skip list.",
        "Removed duplicate: dupe-a (same book_id as dupe-b)",
        "Removed 1 duplicate books.",
        "Found 5 favorite books in feed.",
        "Removed: gone",
        "Removed 1 books not in feed.",
        "Created: New One",
        "Updated: Renamed Legacy",
        "Skipping 'No Cover' - no image available",
        "Failed to download image for 'Fails': boom",
        "Skipping 'Fails' - no image available",
        "Updated: Dupe Book",
        "",
        "Created: 1, Updated: 2, Skipped: 2",
    ]


def test_sync_favorites_with_an_empty_feed_removes_every_book(
    favorites: Shelf, feed: Feed, capsys: pytest.CaptureFixture[str]
) -> None:
    stored(favorites, "one", "1", "one.jpg")
    stored(favorites, "skipped", SKIPPED_ID, "skipped.jpg")
    feed()

    counts = shelves.sync(favorites)

    assert counts == Counter()
    assert names(favorites.store.books_dir) == []
    assert names(favorites.store.images_dir) == []
    printed = capsys.readouterr().out
    assert "No favorite books found in feed." in printed
    assert "Removed 1 books not in feed." in printed


def test_sync_reading_mirrors_the_feed(
    reading: Shelf,
    downloads: list[str],
    lookups: list[str],
    feed: Feed,
    capsys: pytest.CaptureFixture[str],
) -> None:
    stored(reading, "gone", "999", "gone.jpg")
    stored(reading, "skipped", SKIPPED_ID)
    stored(reading, "dupe-a", "100", "a.jpg")
    stored(reading, "dupe-b", "100", "b.jpg")
    requests_made = feed(
        book("100", "New One"),
        book("300", "No Cover", image_url=None, isbn=""),
        book(SKIPPED_ID, "Skipped"),
    )

    counts = shelves.sync(reading)

    assert requests_made == [(CURRENTLY_READING.feed_url, CURRENTLY_READING.skip_ids)]
    assert counts == Counter({Outcome.CREATED: 1, Outcome.SKIPPED: 1})
    assert names(reading.store.books_dir) == ["dupe-a.md", "dupe-b.md", "new-one.md"]
    assert capsys.readouterr().out.splitlines() == [
        "Fetching currently-reading books from Goodreads...",
        "Removed: skipped",
        "Removed 1 books from skip list.",
        "Found 2 books in feed.",
        "Removed: gone",
        "Removed 1 books not in feed.",
        "Saved: New One",
        "Skipping 'No Cover' - no image available",
        "",
        "Saved: 1, Skipped: 1",
    ]


def test_sync_reading_with_an_empty_feed_removes_every_book(
    reading: Shelf, feed: Feed, capsys: pytest.CaptureFixture[str]
) -> None:
    stored(reading, "one", "1", "one.jpg")
    feed()

    assert shelves.sync(reading) == Counter()
    assert names(reading.store.books_dir) == []
    assert "No books found in feed." in capsys.readouterr().out
