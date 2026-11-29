from pathlib import Path

import pytest

from scripts import book

BOOK_FILE = """+++
title = "Example"
author = "Someone"
isbn = ""
image = ""
+++
"""


@pytest.fixture(autouse=True)
def no_network(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(book, "fetch_goodreads", lambda *_args: ("", ""))
    monkeypatch.setattr(book, "fetch_description", lambda *_args: "")


def test_fill_book_sets_missing_fields_and_keeps_existing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    file = tmp_path / "example.md"
    file.write_text(BOOK_FILE.replace('isbn = ""', 'isbn = "999"'), encoding="utf-8")
    monkeypatch.setattr(book, "download_cover", lambda *_args: True)
    book.fill_book(file)
    text = file.read_text(encoding="utf-8")
    assert 'isbn = "999"' in text
    assert 'image = "images/reading/example.jpg"' in text
    assert text.endswith('"\n+++\n')


def test_fill_book_leaves_image_empty_when_cover_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    file = tmp_path / "example.md"
    file.write_text(BOOK_FILE, encoding="utf-8")
    monkeypatch.setattr(book, "fetch_isbn", lambda *_args: "123")
    monkeypatch.setattr(book, "download_cover", lambda *_args: False)
    book.fill_book(file)
    text = file.read_text(encoding="utf-8")
    assert 'isbn = "123"' in text
    assert 'image = ""' in text


def test_fill_book_sets_goodreads_link_and_description(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    file = tmp_path / "example.md"
    file.write_text(BOOK_FILE.replace('isbn = ""', 'isbn = "999"'), encoding="utf-8")
    monkeypatch.setattr(book, "download_cover", lambda *_args: False)
    monkeypatch.setattr(
        book,
        "fetch_goodreads",
        lambda *_args: ("https://www.goodreads.com/book/show/42", "42"),
    )
    monkeypatch.setattr(book, "fetch_description", lambda *_args: 'A "good" book.')
    book.fill_book(file)
    text = file.read_text(encoding="utf-8")
    assert 'goodreads_url = "https://www.goodreads.com/book/show/42"' in text
    assert 'goodreads_book_id = "42"' in text
    assert 'description = "A \\"good\\" book."' in text


def test_add_book_creates_the_file_named_after_title_and_author(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(book, "BOOKS", tmp_path)
    file = book.add_book(
        "Einstein's Dreams", "Alan Lightman", "0000", 1000, "non-fiction"
    )
    assert file == tmp_path / "einsteins-dreams-alan-lightman.md"
    text = file.read_text(encoding="utf-8")
    assert 'title = "Einstein\'s Dreams"' in text
    assert "order = 1000" in text
    assert 'category = "non-fiction"' in text
    assert 'isbn = "0000"' in text


def test_add_book_refuses_an_existing_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(book, "BOOKS", tmp_path)
    book.add_book("Example", "Someone", "", 1000, "fiction")
    with pytest.raises(SystemExit):
        book.add_book("Example", "Someone", "", 1000, "fiction")


def test_slug_matches_the_existing_book_files() -> None:
    assert (
        book._slug("High Output Management", "Andrew S. Grove")
        == "high-output-management-andrew-s-grove"
    )
