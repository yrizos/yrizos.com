"""Add a book or fill a book file's missing fields.

Add: `python scripts/book.py --title T --author A --isbn I --order 1000`
Fill: `python scripts/book.py --file blog/content/reading/BOOK.md`
"""

import argparse
import html
import json
import pathlib
import re
from collections.abc import Callable, Iterator
from functools import cache

import requests
from rich.console import Console

console = Console(highlight=False)


def _say(message: str, style: str = "") -> None:
    console.print(message, style=style, markup=False)


ROOT = pathlib.Path(__file__).resolve().parent.parent
BOOKS = ROOT / "blog" / "content" / "reading"
DEFAULT_ORDER = 1000
CATEGORIES = ["currently-reading", "non-fiction", "fiction"]
LOOKUP_TIMEOUT = 5
DOWNLOAD_TIMEOUT = 30
# A missing cover comes back as a small "no image available" placeholder (1.7 KB seen), so a real cover is far larger.
MIN_COVER_BYTES = 10 * 1024
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "image/avif,image/webp,image/apng,image/svg+xml,image/*,*/*;q=0.8",
}


def _json(url: str) -> dict:
    try:
        response = requests.get(url, timeout=LOOKUP_TIMEOUT)
        return response.json() if response.status_code == 200 else {}
    except (requests.RequestException, ValueError):
        return {}


@cache
def _google_volume(query: str) -> dict:
    items = _json(f"https://www.googleapis.com/books/v1/volumes?q={query}").get("items")
    return items[0].get("volumeInfo", {}) if items else {}


def _google_isbn(volume: dict) -> str:
    ids = {
        i.get("type"): i.get("identifier")
        for i in volume.get("industryIdentifiers", [])
    }
    return ids.get("ISBN_10") or ids.get("ISBN_13") or ""


def _google_cover(query: str) -> str | None:
    links = _google_volume(query).get("imageLinks", {})
    return links.get("extraLarge") or links.get("large")


@cache
def _open_library_doc(query: str) -> dict:
    docs = _json(f"https://openlibrary.org/search.json?q={query}&limit=1").get("docs")
    return docs[0] if docs else {}


def _open_library_isbn(isbn: str) -> str:
    return f"https://covers.openlibrary.org/b/isbn/{isbn}-L.jpg"


def _open_library_cover(query: str) -> str | None:
    cover_id = _open_library_doc(query).get("cover_i")
    return f"https://covers.openlibrary.org/b/id/{cover_id}-L.jpg" if cover_id else None


def _query(title: str, author: str) -> str:
    return f"{title} {author}".strip().replace(" ", "+")


def fetch_isbn(title: str, author: str) -> str:
    """Return the ISBN found for a book, Google Books first, Open Library if that has none."""
    query = _query(title, author)
    _say("  Google Books by title and author")
    isbn = _google_isbn(_google_volume(query))
    if not isbn:
        _say("    no ISBN listed")
        _say("  Open Library by title and author")
        isbn = next(iter(_open_library_doc(query).get("isbn", [])), "")
    _say(f"    found {isbn}" if isbn else "    no ISBN listed")
    return isbn


def fetch_goodreads(isbn: str) -> tuple[str, str]:
    """Return the Goodreads url and book id for an ISBN, or two empty strings."""
    _say(f"  Goodreads by ISBN {isbn}")
    try:
        response = requests.get(
            f"https://www.goodreads.com/book/isbn/{isbn}",
            headers={"User-Agent": HEADERS["User-Agent"]},
            timeout=DOWNLOAD_TIMEOUT,
        )
    except requests.RequestException as err:
        _say(f"    lookup failed: {err}")
        return "", ""
    match = re.search(r"/book/show/(\d+)", response.url)
    if not match:
        _say("    no book page found")
        return "", ""
    _say(f"    found book {match.group(1)}")
    return f"https://www.goodreads.com/book/show/{match.group(1)}", match.group(1)


def fetch_description(isbn: str, title: str, author: str) -> str:
    """Return the Google Books description of a book with its markup removed, or an empty string."""
    _say("  Google Books")
    query = f"isbn:{isbn}" if isbn else _query(title, author)
    text = _google_volume(query).get("description", "")
    description = html.unescape(re.sub(r"<[^>]+>", " ", text)).strip()
    _say("    found a description" if description else "    no description listed")
    return description


@cache
def _goodreads_page(url: str) -> str:
    try:
        return requests.get(
            url, headers={"User-Agent": HEADERS["User-Agent"]}, timeout=DOWNLOAD_TIMEOUT
        ).text
    except requests.RequestException:
        return ""


def _goodreads_cover(url: str) -> str | None:
    match = re.search(r'"image":"([^"]+)"', _goodreads_page(url))
    return match.group(1) if match else None


def _sources(
    isbn: str, title: str, author: str, goodreads_url: str
) -> Iterator[tuple[str, Callable[[], str | None]]]:
    """Yield (name, lookup) for every cover source, so a lookup only runs when it is reached."""
    isbn = isbn.strip()
    if len(isbn) >= 10:
        yield "Open Library by ISBN", lambda: _open_library_isbn(isbn)
        yield "Google Books by ISBN", lambda: _google_cover(f"isbn:{isbn}")
    if title:
        query = _query(title, author)
        yield "Google Books by title and author", lambda: _google_cover(query)
        yield "Open Library by title and author", lambda: _open_library_cover(query)
    if goodreads_url:
        yield "Goodreads page", lambda: _goodreads_cover(goodreads_url)


def download_cover(
    isbn: str, title: str, author: str, goodreads_url: str, output: pathlib.Path
) -> bool:
    """Save the first source's cover that is a real image, reporting every step."""
    for name, lookup in _sources(isbn, title, author, goodreads_url):
        _say(f"  {name}")
        url = lookup()
        if not url:
            _say("    no cover listed")
            continue
        _say(f"    downloading {url}")
        try:
            response = requests.get(url, headers=HEADERS, timeout=DOWNLOAD_TIMEOUT)
            response.raise_for_status()
        except requests.RequestException as err:
            _say(f"    download failed: {err}")
            continue
        size = len(response.content)
        if size < MIN_COVER_BYTES:
            _say(f"    rejected: {size} bytes is too small to be a cover")
            continue
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(response.content)
        _say(f"    saved {size} bytes from {name} to {output}")
        return True
    _say("    no source had a cover")
    return False


def _get(text: str, key: str) -> str:
    match = re.search(rf'^{key} = "(.*)"$', text, re.M)
    return json.loads(f'"{match.group(1)}"') if match else ""


def _set(text: str, key: str, value: str) -> str:
    line = f"{key} = {json.dumps(value, ensure_ascii=False)}"
    pattern = re.compile(rf"^{key} = .*$", re.M)
    if pattern.search(text):
        return pattern.sub(lambda _: line, text, count=1)
    # The first "+++" opens the front matter at the start of the file, so the first "\n+++\n" closes it.
    return text.replace("\n+++\n", f"\n{line}\n+++\n", 1)


HEADER_STYLE = "bold yellow"

NEW_BOOK = """+++
title = {title}
author = {author}
order = {order}
category = {category}
draft = false
goodreads_url = ""
goodreads_book_id = ""
isbn = {isbn}
image = ""
description = ""
+++
"""


def _slug(title: str, author: str) -> str:
    text = re.sub(r"['\u2019]", "", f"{title} {author}".lower())
    return re.sub(r"\W+", "-", text).strip("-")


def add_book(
    title: str, author: str, isbn: str, order: int, category: str
) -> pathlib.Path:
    """Create the book file with the details given, ready for fill_book to complete."""
    file = BOOKS / f"{_slug(title, author)}.md"
    if file.exists():
        raise SystemExit(f"{file} already exists")
    file.write_text(
        NEW_BOOK.format(
            title=json.dumps(title, ensure_ascii=False),
            author=json.dumps(author, ensure_ascii=False),
            order=order,
            category=json.dumps(category),
            isbn=json.dumps(isbn),
        ),
        encoding="utf-8",
    )
    return file


def fill_book(file: pathlib.Path) -> None:
    """Add the isbn, goodreads link, cover and description the book file lacks, leaving what it has untouched."""
    text = file.read_text(encoding="utf-8")
    title, author = _get(text, "title"), _get(text, "author")
    isbn = _get(text, "isbn")
    _say(title, "bold green")

    if isbn:
        _say(f"I already have the ISBN: {isbn}", HEADER_STYLE)
    else:
        _say("I'm trying to fetch ISBN", HEADER_STYLE)
        isbn = fetch_isbn(title, author)
        if isbn:
            text = _set(text, "isbn", isbn)

    if _get(text, "goodreads_url"):
        _say("I already have the Goodreads link", HEADER_STYLE)
    elif isbn:
        _say("I'm trying to fetch the Goodreads link", HEADER_STYLE)
        url, book_id = fetch_goodreads(isbn)
        if url:
            text = _set(_set(text, "goodreads_url", url), "goodreads_book_id", book_id)

    if _get(text, "image"):
        _say("I already have the cover", HEADER_STYLE)
    else:
        _say("I'm trying to fetch cover", HEADER_STYLE)
        image = f"images/reading/{file.stem}.jpg"
        if download_cover(
            isbn,
            title,
            author,
            _get(text, "goodreads_url"),
            ROOT / "blog" / "assets" / image,
        ):
            text = _set(text, "image", image)

    if _get(text, "description"):
        _say("I already have the description", HEADER_STYLE)
    else:
        _say("I'm trying to fetch the description", HEADER_STYLE)
        description = fetch_description(isbn, title, author)
        if description:
            text = _set(text, "description", description)
    file.write_text(text, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Add a book, or fill an existing book file's missing fields"
    )
    parser.add_argument("--file", type=pathlib.Path)
    parser.add_argument("--title")
    parser.add_argument("--author")
    parser.add_argument("--isbn", default="")
    parser.add_argument("--order", type=int, default=DEFAULT_ORDER)
    parser.add_argument("--category", choices=CATEGORIES)
    args = parser.parse_args()
    if args.title:
        if not args.author:
            parser.error("--author is required with --title")
        if not args.category:
            parser.error("--category is required with --title")
        file = add_book(args.title, args.author, args.isbn, args.order, args.category)
    elif args.file:
        file = args.file
    else:
        parser.error("--title or --file is required")
    fill_book(file)


if __name__ == "__main__":
    main()
