from datetime import UTC, datetime

import feedparser
import pytest

from scripts.common import ScriptError
from scripts.posts import feed
from scripts.posts.model import BlogPost
from tests.helpers import feed_result, make_post


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Hello, World! 2024", "hello-world-2024"),
        ("  Spaced   out  ", "spaced-out"),
        ("snake_case_title", "snake-case-title"),
        ("-lead-", "-lead-"),
        ("Ünïcode Tïtle", "ünïcode-tïtle"),
        ("!!!", "post"),
        ("", "post"),
    ],
)
def test_slugify(title: str, expected: str) -> None:
    assert feed.slugify(title) == expected


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://example.com/path?x=1#frag", "https://example.com/path"),
        ("https://example.com", "https://example.com"),
        ("http://a.b/c/d/?q#f", "http://a.b/c/d/"),
    ],
)
def test_clean_url_drops_query_and_fragment(url: str, expected: str) -> None:
    assert feed.clean_url(url) == expected


@pytest.mark.parametrize(
    ("raw", "fallback", "expected"),
    [
        ("Mon, 01 Jan 2024 00:00:00 +0000", None, datetime(2024, 1, 1, tzinfo=UTC)),
        ("Mon, 01 Jan 2024 05:00:00 +0200", None, datetime(2024, 1, 1, 3, tzinfo=UTC)),
        ("Mon, 01 Jan 2024 00:00:00 -0000", None, datetime(2024, 1, 1, tzinfo=UTC)),
        (None, "Tue, 02 Jan 2024 10:00:00 GMT", datetime(2024, 1, 2, 10, tzinfo=UTC)),
        ("", "Tue, 02 Jan 2024 10:00:00 GMT", datetime(2024, 1, 2, 10, tzinfo=UTC)),
    ],
)
def test_parse_publish_date_returns_utc(
    raw: str | None, fallback: str | None, expected: datetime
) -> None:
    assert feed.parse_publish_date(raw, fallback, "Title") == expected


def test_parse_publish_date_requires_a_date() -> None:
    with pytest.raises(ValueError, match="Post 'Title' is missing a publish date"):
        feed.parse_publish_date(None, None, "Title")


def test_extract_tags_keeps_order_and_drops_blanks_and_duplicates() -> None:
    entry = {
        "tags": [
            {"term": "python"},
            {"term": " testing "},
            {"term": "python"},
            {"term": ""},
            {},
        ]
    }

    assert feed.extract_tags(entry) == ("python", "testing")


def test_extract_tags_without_tags() -> None:
    assert feed.extract_tags({}) == ()


def _entry(title: str | None) -> dict[str, str | None]:
    return {"title": title}


def _parse(entry: feed.Entry) -> BlogPost:
    if entry["title"] == "Broken":
        raise ValueError("boom")
    return make_post(title=entry["title"])


def test_fetch_feed_returns_the_parsed_posts(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        feedparser, "parse", lambda _url: feed_result(_entry("One"), _entry("Two"))
    )

    posts = feed.fetch_feed(
        "https://example.com/feed", source="Test", parse_entry=_parse
    )

    assert [post.title for post in posts] == ["One", "Two"]


def test_fetch_feed_raises_when_the_feed_cannot_be_parsed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        feedparser, "parse", lambda _url: feed_result(bozo=True, error="not xml")
    )

    with pytest.raises(ScriptError, match="Failed to parse Test feed: not xml"):
        feed.fetch_feed("https://example.com/feed", source="Test", parse_entry=_parse)


def test_fetch_feed_reports_and_skips_bad_entries(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(
        feedparser,
        "parse",
        lambda _url: feed_result(_entry(None), _entry("Broken"), _entry("Fine")),
    )

    posts = feed.fetch_feed(
        "https://example.com/feed", source="Test", parse_entry=_parse
    )

    assert [post.title for post in posts] == ["Fine"]
    printed = capsys.readouterr().out
    assert "Skipping entry without a title." in printed
    assert "Skipping Test entry 'Broken': boom" in printed


def test_fetch_feed_leaves_out_entries_the_skip_predicate_matches(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        feedparser, "parse", lambda _url: feed_result(_entry("One"), _entry("Two"))
    )

    posts = feed.fetch_feed(
        "https://example.com/feed",
        source="Test",
        parse_entry=_parse,
        skip=lambda entry: entry["title"] == "One",
    )

    assert [post.title for post in posts] == ["Two"]
