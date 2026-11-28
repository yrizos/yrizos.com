from collections.abc import Mapping
from types import SimpleNamespace

import feedparser
import pytest
import requests

from scripts.books import goodreads
from scripts.books.model import Book
from tests.helpers import FakeResponse, feed_result


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Hello, World!", "hello-world"),
        (
            "The Pragmatic Programmer-Andrew Hunt",
            "the-pragmatic-programmer-andrew-hunt",
        ),
        ("--a--b--", "a-b"),
        ("snake_case", "snake_case"),
        ("Ünïcode  Tïtle", "ünïcode-tïtle"),
        ("!!!", ""),
    ],
)
def test_slugify(text: str, expected: str) -> None:
    assert goodreads.slugify(text) == expected


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://g/b/1?utm_medium=api&utm_source=rss", "https://g/b/1"),
        ("https://g/b/1?x=1&utm_medium=api&utm_source=rss", "https://g/b/1?x=1"),
        ("https://g/b/1", "https://g/b/1"),
    ],
)
def test_clean_goodreads_url(url: str, expected: str) -> None:
    assert goodreads.clean_goodreads_url(url) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Tue, 02 Jan 2024 12:00:00 +0000", "2024-01-02"),
        ("", None),
        ("garbage", None),
        ("Tue, 02 Jan 2024", None),
    ],
)
def test_parse_goodreads_date(raw: str, expected: str | None) -> None:
    assert goodreads.parse_goodreads_date(raw) == expected


def test_feed_url_names_the_shelf() -> None:
    assert goodreads.FEED_URL.format(shelf="favorites").endswith("&shelf=favorites")
    assert "{" not in goodreads.FEED_URL.format(shelf="x")


def entry(**overrides: str) -> dict[str, str]:
    return {
        "book_id": " 123 ",
        "title": " The Pragmatic Programmer ",
        "author_name": "Andrew Hunt",
        "isbn": "9780201616224",
        "link": "https://www.goodreads.com/book/show/123?utm_medium=api&utm_source=rss",
        "user_rating": "5",
        "user_read_at": "Tue, 02 Jan 2024 12:00:00 +0000",
        "user_date_added": "Wed, 03 Jan 2024 09:00:00 +0000",
        "book_large_image_url": " https://example.com/large.jpg ",
        "book_image_url": "https://example.com/small.jpg",
        "user_shelves": "favorites, software, ,Engineering, FAVORITES",
    } | overrides


def test_parse_entry_fills_every_field() -> None:
    assert goodreads.parse_entry(entry()) == Book(
        title="The Pragmatic Programmer",
        author="Andrew Hunt",
        slug="the-pragmatic-programmer-andrew-hunt",
        goodreads_url="https://www.goodreads.com/book/show/123",
        book_id="123",
        isbn="9780201616224",
        image_url="https://example.com/large.jpg",
        rating="5",
        date_read="2024-01-02",
        date_added="2024-01-03",
        tags=("software", "Engineering"),
    )


def test_parse_entry_falls_back_to_the_small_image() -> None:
    book = goodreads.parse_entry(entry(book_large_image_url=""))

    assert book.image_url == "https://example.com/small.jpg"


def test_parse_entry_without_images() -> None:
    book = goodreads.parse_entry(entry(book_large_image_url="", book_image_url=""))

    assert book.image_url is None


def test_parse_entry_keeps_an_unparseable_read_date_as_written() -> None:
    book = goodreads.parse_entry(entry(user_read_at="sometime in 2019"))

    assert book.date_read == "sometime in 2019"


def test_parse_entry_without_dates_or_shelves() -> None:
    minimal = {
        key: value
        for key, value in entry().items()
        if key
        not in {
            "user_read_at",
            "user_date_added",
            "user_shelves",
        }
    }

    book = goodreads.parse_entry(minimal)

    assert book.date_read == ""
    assert book.date_added is None
    assert book.tags == ()


def test_fetch_books_leaves_out_skipped_ids(monkeypatch: pytest.MonkeyPatch) -> None:
    requested = []

    def parse(url: str) -> SimpleNamespace:
        requested.append(url)
        return feed_result(entry(), entry(book_id="456", title="Other"))

    monkeypatch.setattr(feedparser, "parse", parse)

    books = goodreads.fetch_books("https://example.com/feed", {"123"})

    assert [book.book_id for book in books] == ["456"]
    assert requested == ["https://example.com/feed"]


def test_fetch_books_reports_a_feed_that_cannot_be_parsed(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(
        feedparser, "parse", lambda _url: feed_result(bozo=True, error="not xml")
    )

    assert goodreads.fetch_books("https://example.com/feed", set()) == []
    assert "Error parsing RSS feed: not xml" in capsys.readouterr().out


ISBN = "9780132350884"
ISBN_COVER = f"https://covers.openlibrary.org/b/isbn/{ISBN}-L.jpg"
NOTHING = FakeResponse(payload={"items": [], "docs": []})


def google(**image_links: str) -> FakeResponse:
    return FakeResponse(
        payload={"items": [{"volumeInfo": {"imageLinks": image_links}}]}
    )


@pytest.fixture
def http(monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """Replace requests.head and requests.get with scripted answers, recording calls.

    Set `head`, `google_isbn`, `google_title` or `open_library` to a response, or to
    an exception to raise.
    """
    state = SimpleNamespace(
        calls=[],
        head=FakeResponse(status_code=404),
        google_isbn=NOTHING,
        google_title=NOTHING,
        open_library=NOTHING,
    )

    def answer(response: FakeResponse | Exception) -> FakeResponse:
        if isinstance(response, Exception):
            raise response
        return response

    def head(url: str, timeout: int) -> FakeResponse:
        assert timeout == goodreads.LOOKUP_TIMEOUT
        state.calls.append(("head", url))
        return answer(state.head)

    def get(url: str, timeout: int) -> FakeResponse:
        assert timeout == goodreads.LOOKUP_TIMEOUT
        state.calls.append(("get", url))
        if "googleapis" in url:
            return answer(state.google_isbn if "q=isbn:" in url else state.google_title)
        return answer(state.open_library)

    monkeypatch.setattr(requests, "head", head)
    monkeypatch.setattr(requests, "get", get)
    return state


def test_find_cover_url_prefers_the_open_library_isbn_cover(
    http: SimpleNamespace,
) -> None:
    http.head = FakeResponse(status_code=200)

    assert goodreads.find_cover_url(ISBN, "Clean Code", "Robert Martin") == ISBN_COVER
    assert http.calls == [("head", ISBN_COVER)]


def test_find_cover_url_then_asks_google_books_for_the_isbn(
    http: SimpleNamespace,
) -> None:
    http.google_isbn = google(extraLarge="https://books.google.com/isbn.jpg")

    result = goodreads.find_cover_url(ISBN, "Clean Code", "Robert Martin")

    assert result == "https://books.google.com/isbn.jpg"
    assert [kind for kind, _ in http.calls] == ["head", "get"]


def test_find_cover_url_falls_through_in_order(http: SimpleNamespace) -> None:
    http.open_library = FakeResponse(payload={"docs": [{"cover_i": 12345}]})

    result = goodreads.find_cover_url(ISBN, "Clean Code", "Robert Martin")

    assert result == "https://covers.openlibrary.org/b/id/12345-L.jpg"
    assert [kind for kind, _ in http.calls] == ["head", "get", "get", "get"]
    assert "covers.openlibrary.org/b/isbn" in http.calls[0][1]
    assert "q=isbn:" in http.calls[1][1]
    assert "googleapis" in http.calls[2][1]
    assert "q=Clean+Code+Robert+Martin" in http.calls[2][1]
    assert (
        "openlibrary.org/search.json?q=Clean+Code+Robert+Martin&limit=1"
        in http.calls[3][1]
    )


def test_find_cover_url_uses_the_large_google_image_when_there_is_no_extra_large(
    http: SimpleNamespace,
) -> None:
    http.google_title = google(large="https://books.google.com/large.jpg")

    assert goodreads.find_cover_url("", "Dune", "Frank Herbert") == (
        "https://books.google.com/large.jpg"
    )


def test_find_cover_url_skips_isbn_lookups_for_a_short_isbn(
    http: SimpleNamespace,
) -> None:
    http.google_title = google(large="cover")

    goodreads.find_cover_url("123", "Dune", "")

    assert [url.split("?q=")[1] for _, url in http.calls] == ["Dune"]


def test_find_cover_url_without_a_title_or_isbn_makes_no_requests(
    http: SimpleNamespace,
) -> None:
    assert goodreads.find_cover_url("", "", "Someone") is None
    assert http.calls == []


def test_find_cover_url_returns_none_when_nothing_matches(
    http: SimpleNamespace,
) -> None:
    assert goodreads.find_cover_url(ISBN, "Clean Code", "Robert Martin") is None
    assert len(http.calls) == 4


FAILURES = [
    requests.ConnectionError("down"),
    FakeResponse(status_code=500),
    FakeResponse(payload=ValueError("not json")),
]
OPEN_LIBRARY_HIT = FakeResponse(payload={"docs": [{"cover_i": 7}]})


@pytest.mark.parametrize("failure", [FAILURES[0], FAILURES[1]])
def test_find_cover_url_survives_a_failing_isbn_check(
    http: SimpleNamespace, failure: FakeResponse | Exception
) -> None:
    http.head = failure
    http.open_library = OPEN_LIBRARY_HIT

    assert goodreads.find_cover_url(ISBN, "Clean Code", "Robert Martin") == (
        "https://covers.openlibrary.org/b/id/7-L.jpg"
    )


@pytest.mark.parametrize("failure", FAILURES)
def test_find_cover_url_survives_failing_google_books(
    http: SimpleNamespace, failure: FakeResponse | Exception
) -> None:
    http.google_isbn = http.google_title = failure
    http.open_library = OPEN_LIBRARY_HIT

    assert goodreads.find_cover_url(ISBN, "Clean Code", "Robert Martin") == (
        "https://covers.openlibrary.org/b/id/7-L.jpg"
    )


@pytest.mark.parametrize("failure", FAILURES)
def test_find_cover_url_returns_none_when_every_service_fails(
    http: SimpleNamespace, failure: FakeResponse | Exception
) -> None:
    http.google_isbn = http.google_title = http.open_library = failure

    assert goodreads.find_cover_url(ISBN, "Clean Code", "Robert Martin") is None


def test_find_cover_url_ignores_a_google_result_without_images(
    http: SimpleNamespace,
) -> None:
    http.google_isbn = FakeResponse(payload={"items": [{"volumeInfo": {}}]})
    http.google_title = FakeResponse(payload={"items": [{}]})

    assert goodreads.find_cover_url(ISBN, "T", "A") is None


def test_image_referers_cover_goodreads_hosts() -> None:
    hosts: Mapping[str, str] = goodreads.IMAGE_REFERERS

    assert set(hosts) == {"goodreads.com", "gr-assets.com"}
    assert set(hosts.values()) == {"https://www.goodreads.com/"}
