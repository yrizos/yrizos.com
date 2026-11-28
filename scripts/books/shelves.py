"""The two Goodreads shelves and the sync that mirrors them into content files."""

from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from enum import StrEnum

import requests

from ..common import BLOG_DIR, download_image, image_filename, render_front_matter
from .goodreads import FEED_URL, IMAGE_REFERERS, fetch_books, find_cover_url
from .model import Book
from .store import BookStore


class Outcome(StrEnum):
    CREATED = "created"
    UPDATED = "updated"
    SKIPPED = "skipped"


type FieldsBuilder = Callable[[Book, str], dict[str, object]]


@dataclass(frozen=True, slots=True, kw_only=True)
class Shelf:
    """How one Goodreads shelf is fetched, stored and reported."""

    name: str  # the shelf name in the feed URL
    description: str  # how progress messages refer to the shelf
    noun: str  # how progress messages count its books
    skip_ids: frozenset[str]
    store: BookStore
    image_prefix: str  # where covers live, relative to blog/assets
    fields: FieldsBuilder
    labels: Mapping[Outcome, str]  # progress and summary wording per outcome
    track_by_book_id: bool  # update the existing file, and drop duplicates, by book_id

    @property
    def feed_url(self) -> str:
        return FEED_URL.format(shelf=self.name)


# Books left out of every shelf.
SKIP_EVERYWHERE = frozenset(
    {"29630264", "40186304", "32855235", "7930361160", "216017751"}
)
FAVORITES_SKIP_IDS = SKIP_EVERYWHERE | frozenset(
    [
        "41832736",
        "16146899",
        "46184813",
        "64238935",
        "5973243",
        "6416196",
        "17340660",
        "60233239",
        "36223859",
        "57987464",
        "8176978",
        "36844711",
        "56377548",
        "8442726",
        "6567483",
        "56791389",
        "126917757",
        "6488124",
        "52949193",
        "18938240",
        "20572455",
        "8123311",
        "6219313",
        "62193738",
        "40053399",
        "43812338",
        "34810395",
        "40396699",
    ]
)


def _core_fields(book: Book) -> dict[str, object]:
    return {
        "title": book.title,
        "author": book.author,
        "draft": False,
        "goodreads_url": book.goodreads_url,
        "book_id": book.book_id,
        "isbn": book.isbn,
    }


def _favorite_fields(book: Book, image: str) -> dict[str, object]:
    fields = {**_core_fields(book), "rating": book.rating, "image": image}
    if book.date_read:
        fields["date_read"] = book.date_read
    if book.tags:
        fields["tags"] = book.tags
    return fields


def _reading_fields(book: Book, image: str) -> dict[str, object]:
    fields = {**_core_fields(book), "image": image}
    if book.date_added:
        fields["date"] = book.date_added
    return fields


FAVORITES = Shelf(
    name="favorites",
    description="favorite books",
    noun="favorite books",
    skip_ids=FAVORITES_SKIP_IDS,
    store=BookStore(
        books_dir=BLOG_DIR / "content/books/recommendations",
        images_dir=BLOG_DIR / "assets/images/books/recommendations",
    ),
    image_prefix="images/books/recommendations",
    fields=_favorite_fields,
    labels={
        Outcome.CREATED: "Created",
        Outcome.UPDATED: "Updated",
        Outcome.SKIPPED: "Skipped",
    },
    track_by_book_id=True,
)

CURRENTLY_READING = Shelf(
    name="currently-reading",
    description="currently-reading books",
    noun="books",
    skip_ids=SKIP_EVERYWHERE,
    store=BookStore(
        books_dir=BLOG_DIR / "content/books/currently-reading",
        images_dir=BLOG_DIR / "assets/images/books/currently-reading",
    ),
    image_prefix="images/books/currently-reading",
    fields=_reading_fields,
    labels={Outcome.CREATED: "Saved", Outcome.SKIPPED: "Skipped"},
    track_by_book_id=False,
)


def _ensure_image(shelf: Shelf, book: Book) -> str | None:
    """Download the book's cover if needed and return its path relative to assets/."""
    url = book.image_url or find_cover_url(book.isbn, book.title, book.author)
    if not url:
        return None

    filename = image_filename(book.slug, url)
    local_path = shelf.store.images_dir / filename
    if not local_path.exists():
        try:
            download_image(url, local_path, IMAGE_REFERERS)
        except (requests.RequestException, OSError) as err:
            print(f"Failed to download image for '{book.title}': {err}")
            return None
    return f"{shelf.image_prefix}/{filename}"


def process_book(shelf: Shelf, book: Book) -> Outcome:
    """Write the book's content file, creating it or updating the existing one."""
    existing = shelf.store.find(book.book_id) if shelf.track_by_book_id else None

    image = (existing.image if existing else None) or _ensure_image(shelf, book)
    if not image:
        action = "Skipping update for" if existing else "Skipping"
        print(f"{action} '{book.title}' - no image available")
        return Outcome.SKIPPED

    path = existing.path if existing else shelf.store.books_dir / f"{book.slug}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        f"{render_front_matter(shelf.fields(book, image))}\n", encoding="utf-8"
    )

    outcome = Outcome.UPDATED if existing else Outcome.CREATED
    print(f"{shelf.labels[outcome]}: {book.title}")
    return outcome


def _remove_not_in_feed(shelf: Shelf, feed_ids: set[str]) -> None:
    keep = feed_ids | shelf.skip_ids
    removed = shelf.store.remove_where(lambda book_id: book_id not in keep)
    if removed:
        print(f"Removed {removed} books not in feed.")


def sync(shelf: Shelf) -> Counter[Outcome]:
    """Mirror a Goodreads shelf into content files and return the outcome counts."""
    print(f"Fetching {shelf.description} from Goodreads...")

    removed = shelf.store.remove_where(lambda book_id: book_id in shelf.skip_ids)
    if removed:
        print(f"Removed {removed} books from skip list.")
    if shelf.track_by_book_id:
        shelf.store.remove_duplicates()

    books = fetch_books(shelf.feed_url, shelf.skip_ids)
    if not books:
        print(f"No {shelf.noun} found in feed.")
        _remove_not_in_feed(shelf, set())
        return Counter()

    print(f"Found {len(books)} {shelf.noun} in feed.")
    _remove_not_in_feed(shelf, {book.book_id for book in books})

    counts = Counter(process_book(shelf, book) for book in books)
    summary = ", ".join(
        f"{label}: {counts[outcome]}" for outcome, label in shelf.labels.items()
    )
    print(f"\n{summary}")
    return counts
