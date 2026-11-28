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
