"""The book content files and cover images on disk."""

import pathlib
import re
from collections.abc import Callable
from dataclasses import dataclass

BOOK_ID_RE = re.compile(r'book_id\s*=\s*"([^"]+)"')
IMAGE_PATH_RE = re.compile(r'image\s*=\s*"([^"]+)"')


@dataclass(frozen=True, slots=True)
class StoredBook:
    """A book content file, with the front matter values the sync cares about."""

    path: pathlib.Path
    book_id: str | None
    image: str | None
    size: int


def _read(path: pathlib.Path) -> StoredBook:
    content = path.read_text(encoding="utf-8")
    book_id = BOOK_ID_RE.search(content)
    image = IMAGE_PATH_RE.search(content)
    return StoredBook(
        path=path,
        book_id=book_id.group(1) if book_id else None,
        image=image.group(1) if image else None,
        size=len(content),
    )


@dataclass(frozen=True, slots=True)
class BookStore:
    books_dir: pathlib.Path
    images_dir: pathlib.Path

    def scan(self) -> list[StoredBook]:
        """Read every book file, in name order."""
        if not self.books_dir.exists():
            return []
        return [_read(path) for path in sorted(self.books_dir.glob("*.md"))]

    def find(self, book_id: str) -> StoredBook | None:
        """Return the stored book with this book_id, if any."""
        return next((book for book in self.scan() if book.book_id == book_id), None)

    def delete(self, book: StoredBook, *, image: str | None) -> None:
        """Delete a book file and the cover image under `images_dir` named by `image`."""
        book.path.unlink()
        if image:
            (self.images_dir / pathlib.Path(image).name).unlink(missing_ok=True)

    def remove_where(self, should_remove: Callable[[str], bool]) -> int:
        """Delete the books, and their covers, whose book_id matches the predicate."""
        removed = 0
        for book in self.scan():
            if book.book_id and should_remove(book.book_id):
                self.delete(book, image=book.image)
                removed += 1
                print(f"Removed: {book.path.stem}")
        return removed

    def remove_duplicates(self) -> int:
        """Delete books sharing a book_id, keeping the longest file of each group.

        A duplicate's cover image is kept when the surviving file uses it too.
        """
        by_id: dict[str, list[StoredBook]] = {}
        for book in self.scan():
            if book.book_id:
                by_id.setdefault(book.book_id, []).append(book)

        removed = 0
        for group in by_id.values():
            keep, *duplicates = sorted(group, key=lambda book: book.size, reverse=True)
            keep_image = pathlib.Path(keep.image).name if keep.image else None
            for duplicate in duplicates:
                shared = (
                    duplicate.image and pathlib.Path(duplicate.image).name == keep_image
                )
                self.delete(duplicate, image=None if shared else duplicate.image)
                removed += 1
                print(
                    f"Removed duplicate: {duplicate.path.stem} "
                    f"(same book_id as {keep.path.stem})"
                )

        if removed:
            print(f"Removed {removed} duplicate books.")
        return removed
