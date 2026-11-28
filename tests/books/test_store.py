from pathlib import Path

import pytest

from scripts.books.store import BookStore, StoredBook


@pytest.fixture
def store(tmp_path: Path) -> BookStore:
    return BookStore(tmp_path / "books", tmp_path / "images")


def add_book(
    store: BookStore,
    name: str,
    book_id: str | None,
    image: str | None = None,
    extra: str = "",
) -> Path:
    """Write a book file, and the cover it names, into the store."""
    lines = ['title = "T"']
    if book_id:
        lines.append(f'book_id = "{book_id}"')
    if image:
        lines.append(f'image = "images/books/recommendations/{image}"')
        store.images_dir.mkdir(parents=True, exist_ok=True)
        (store.images_dir / image).write_bytes(b"cover")
    path = store.books_dir / f"{name}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(lines) + "\n" + extra, encoding="utf-8")
    return path


def test_scan_of_a_missing_directory_is_empty(store: BookStore) -> None:
    assert store.scan() == []


def test_scan_reads_book_id_and_image_in_name_order(store: BookStore) -> None:
    second = add_book(store, "b-second", "2", "two.jpg")
    first = add_book(store, "a-first", "1")
    (store.books_dir / "notes.txt").write_text("ignored")

    scanned = store.scan()

    assert [book.path for book in scanned] == [first, second]
    assert scanned[0] == StoredBook(
        path=first, book_id="1", image=None, size=first.stat().st_size
    )
    assert scanned[1].image == "images/books/recommendations/two.jpg"


def test_scan_reads_files_without_a_book_id(store: BookStore) -> None:
    add_book(store, "no-id", None)

    assert [book.book_id for book in store.scan()] == [None]


def test_find_returns_the_book_with_that_id(store: BookStore) -> None:
    add_book(store, "one", "1")
    wanted = add_book(store, "two", "2")

    found = store.find("2")

    assert found is not None
    assert found.path == wanted
    assert store.find("3") is None


def test_delete_removes_the_file_and_the_named_cover(store: BookStore) -> None:
    path = add_book(store, "one", "1", "one.jpg")
    book = store.find("1")
    assert book is not None

    store.delete(book, image=book.image)

    assert not path.exists()
    assert not (store.images_dir / "one.jpg").exists()


def test_delete_can_keep_the_cover_and_tolerates_a_missing_one(
    store: BookStore,
) -> None:
    add_book(store, "kept", "1", "kept.jpg")
    add_book(store, "missing", "2", "missing.jpg")
    (store.images_dir / "missing.jpg").unlink()

    for book in store.scan():
        store.delete(book, image=None if book.book_id == "1" else book.image)

    assert (store.images_dir / "kept.jpg").exists()
    assert store.scan() == []


def test_remove_where_deletes_matching_books_and_their_covers(
    store: BookStore, capsys: pytest.CaptureFixture[str]
) -> None:
    add_book(store, "drop", "1", "drop.jpg")
    keep = add_book(store, "keep", "2", "keep.jpg")
    no_id = add_book(store, "no-id", None)

    removed = store.remove_where(lambda book_id: book_id == "1")

    assert removed == 1
    assert sorted(p.name for p in store.books_dir.iterdir()) == [keep.name, no_id.name]
    assert not (store.images_dir / "drop.jpg").exists()
    assert (store.images_dir / "keep.jpg").exists()
    assert capsys.readouterr().out == "Removed: drop\n"


def test_remove_where_on_a_missing_directory_removes_nothing(store: BookStore) -> None:
    assert store.remove_where(lambda book_id: True) == 0


def test_remove_duplicates_keeps_the_longest_file(
    store: BookStore, capsys: pytest.CaptureFixture[str]
) -> None:
    add_book(store, "short", "1", "short.jpg")
    longest = add_book(
        store, "long", "1", "long.jpg", extra='tags = ["many", "tags"]\n'
    )
    add_book(store, "middle", "1", "middle.jpg", extra="x = 1\n")
    other = add_book(store, "other", "2")

    removed = store.remove_duplicates()

    assert removed == 2
    assert sorted(p.name for p in store.books_dir.iterdir()) == [
        longest.name,
        other.name,
    ]
    assert sorted(p.name for p in store.images_dir.iterdir()) == ["long.jpg"]
    printed = capsys.readouterr().out.splitlines()
    assert "Removed duplicate: short (same book_id as long)" in printed
    assert "Removed duplicate: middle (same book_id as long)" in printed
    assert printed[-1] == "Removed 2 duplicate books."


def test_remove_duplicates_keeps_a_cover_the_survivor_shares(store: BookStore) -> None:
    add_book(store, "keep", "1", "shared.jpg", extra="longer = true\n")
    add_book(store, "same-cover", "1", "shared.jpg")
    add_book(store, "own-cover", "1", "unique.jpg")

    store.remove_duplicates()

    assert [p.name for p in store.books_dir.iterdir()] == ["keep.md"]
    assert [p.name for p in store.images_dir.iterdir()] == ["shared.jpg"]


def test_remove_duplicates_deletes_the_cover_when_the_survivor_has_none(
    store: BookStore,
) -> None:
    add_book(store, "keep", "1", None, extra=f'notes = "{"x" * 80}"\n')
    add_book(store, "dupe", "1", "dupe.jpg")

    store.remove_duplicates()

    assert not (store.images_dir / "dupe.jpg").exists()


def test_remove_duplicates_prints_nothing_without_duplicates(
    store: BookStore, capsys: pytest.CaptureFixture[str]
) -> None:
    add_book(store, "one", "1")
    add_book(store, "two", "2")
    add_book(store, "no-id-a", None)
    add_book(store, "no-id-b", None)

    assert store.remove_duplicates() == 0
    assert capsys.readouterr().out == ""
    assert len(list(store.books_dir.iterdir())) == 4
