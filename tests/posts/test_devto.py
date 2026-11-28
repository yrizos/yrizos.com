from collections.abc import Mapping
from datetime import UTC, datetime

import feedparser
import pytest
import requests

from scripts.posts import devto
from tests.helpers import FakeResponse, feed_result

SKIPPED_SLUG = "building-a-chess-game-with-python-and-openai-3knn"


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://dev.to/user/example-title-123", "user/example-title-123"),
        ("https://dev.to/a/b/c", "a/b"),
        ("https://dev.to/user", None),
        ("https://dev.to/", None),
        ("", None),
    ],
)
def test_extract_article_id(url: str, expected: str | None) -> None:
    assert devto.extract_article_id(url) == expected


@pytest.mark.parametrize(
    ("entry", "expected"),
    [
        ({"link": "https://dev.to/user/example-title-123"}, "example-title-123"),
        ({"link": "https://dev.to/user"}, None),
        ({"link": ""}, None),
        ({}, None),
    ],
)
def test_extract_slug(entry: Mapping[str, str], expected: str | None) -> None:
    assert devto.extract_slug(entry) == expected


def serve(
    monkeypatch: pytest.MonkeyPatch, routes: Mapping[str, FakeResponse | Exception]
) -> list[str]:
    """Answer requests.get from `routes`, keyed by a fragment of the URL."""
    requested: list[str] = []

    def get(url: str, timeout: int) -> FakeResponse:
        assert timeout == devto.API_TIMEOUT
        requested.append(url)
        for fragment, response in routes.items():
            if fragment in url:
                if isinstance(response, Exception):
                    raise response
                return response
        raise AssertionError(f"unexpected request: {url}")

    monkeypatch.setattr(requests, "get", get)
    return requested


def test_fetch_article_returns_the_api_payload(monkeypatch: pytest.MonkeyPatch) -> None:
    requested = serve(
        monkeypatch, {"/api/articles/": FakeResponse(payload={"body_markdown": "x"})}
    )

    assert devto.fetch_article("user/slug") == {"body_markdown": "x"}
    assert requested == ["https://dev.to/api/articles/user/slug"]


def test_fetch_article_raises_on_http_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    serve(monkeypatch, {"/api/articles/": FakeResponse(status_code=500)})

    with pytest.raises(requests.HTTPError):
        devto.fetch_article("user/slug")


@pytest.mark.parametrize(
    ("page_title", "expected"),
    [
        ("Testing Series Articles - DEV Community", "Testing"),
        (
            "Learning Python Series\N{RIGHT SINGLE QUOTATION MARK} Articles - DEV Community (extra)",
            "Learning Python",
        ),
        ("A &amp; B Series' Articles - DEV Community", "A & B"),
        ("Plain Title", "Plain Title"),
    ],
)
def test_fetch_series_title_strips_the_site_suffix(
    monkeypatch: pytest.MonkeyPatch, page_title: str, expected: str
) -> None:
    html = f"<html><head><title>{page_title}</title></head></html>"
    requested = serve(monkeypatch, {"/series/": FakeResponse(text=html)})

    assert devto.fetch_series_title("user", 42) == expected
    assert requested == ["https://dev.to/user/series/42"]


@pytest.mark.parametrize(
    "response",
    [
        FakeResponse(text="<html>no title</html>"),
        FakeResponse(status_code=404),
        requests.ConnectionError("down"),
    ],
)
def test_fetch_series_title_returns_none_when_unavailable(
    monkeypatch: pytest.MonkeyPatch, response: FakeResponse | Exception
) -> None:
    serve(monkeypatch, {"/series/": response})

    assert devto.fetch_series_title("user", 42) is None


SERIES = [
    {"id": 10, "collection_id": 42, "published_at": "2023-01-02T00:00:00Z"},
    {"id": 9, "collection_id": 42, "published_at": "2023-01-01T00:00:00Z"},
    {"id": 11, "collection_id": 43, "published_at": "2022-01-01T00:00:00Z"},
]


@pytest.mark.parametrize(
    ("article_id", "expected"), [(9, 1), (10, 2), (11, None), (99, None)]
)
def test_calculate_series_order_counts_by_publish_date_within_the_series(
    monkeypatch: pytest.MonkeyPatch, article_id: int, expected: int | None
) -> None:
    requested = serve(monkeypatch, {"per_page": FakeResponse(payload=SERIES)})

    assert devto.calculate_series_order("user", 42, article_id) == expected
    assert requested == ["https://dev.to/api/articles?username=user&per_page=1000"]


@pytest.mark.parametrize(
    "response",
    [
        FakeResponse(status_code=500),
        FakeResponse(payload=ValueError("not json")),
        requests.ConnectionError("down"),
    ],
)
def test_calculate_series_order_returns_none_when_unavailable(
    monkeypatch: pytest.MonkeyPatch, response: FakeResponse | Exception
) -> None:
    serve(monkeypatch, {"per_page": response})

    assert devto.calculate_series_order("user", 42, 10) is None


def entry(**overrides: object) -> dict[str, object]:
    return {
        "title": "Dev post",
        "published": "Mon, 01 Jan 2024 00:00:00 +0000",
        "link": "https://dev.to/author/dev-post-123?utm=1",
        "tags": [{"term": "feedtag"}],
    } | overrides


def article(**overrides: object) -> dict[str, object]:
    return {
        "body_markdown": "  # Heading\n\nContent  ",
        "cover_image": "https://cdn.example.com/dev-cover.jpg",
        "title": "API title",
        "tag_list": ["python", "writing"],
    } | overrides


@pytest.fixture
def api(monkeypatch: pytest.MonkeyPatch) -> dict[str, object]:
    """The article the Dev.to API serves; tests change it by updating the dict."""
    payload = article()
    monkeypatch.setattr(devto, "fetch_article", lambda _article_id: payload)
    return payload


def test_parse_entry_builds_a_post_from_the_api_article(api: dict[str, object]) -> None:
    post = devto.parse_entry(entry())

    assert post.title == "Dev post"
    assert post.slug == "dev-post"
    assert post.date == datetime(2024, 1, 1, tzinfo=UTC)
    assert post.original_url == "https://dev.to/author/dev-post-123"
    assert post.markdown_body == "# Heading\n\nContent"
    assert post.image_url == "https://cdn.example.com/dev-cover.jpg"
    assert post.image_alt == "API title"
    assert post.tags == ("python", "writing")
    assert post.series_title is None
    assert post.series_order is None


def test_parse_entry_requests_the_article_by_username_and_slug(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    requested = []

    def fetch(article_id: str) -> dict[str, object]:
        requested.append(article_id)
        return article()

    monkeypatch.setattr(devto, "fetch_article", fetch)

    devto.parse_entry(entry())

    assert requested == ["author/dev-post-123"]


def test_parse_entry_accepts_comma_separated_tags(api: dict[str, object]) -> None:
    api["tag_list"] = "a, b,,c"

    assert devto.parse_entry(entry()).tags == ("a", "b", "c")


@pytest.mark.parametrize("tag_list", [[], 5, None])
def test_parse_entry_falls_back_to_the_feed_tags(
    api: dict[str, object], tag_list: object
) -> None:
    api["tag_list"] = tag_list

    assert devto.parse_entry(entry()).tags == ("feedtag",)


def test_parse_entry_without_a_tag_list_uses_the_feed_tags(
    api: dict[str, object],
) -> None:
    del api["tag_list"]

    assert devto.parse_entry(entry()).tags == ("feedtag",)


def test_parse_entry_falls_back_to_the_feed_thumbnail(api: dict[str, object]) -> None:
    del api["cover_image"]
    thumbnails = [{"url": "https://cdn.example.com/thumb.jpg", "title": "Thumb alt"}]

    post = devto.parse_entry(entry(media_thumbnail=thumbnails))

    assert post.image_url == "https://cdn.example.com/thumb.jpg"
    assert post.image_alt == "Thumb alt"


@pytest.mark.parametrize("thumbnails", [None, "text", [{"title": "no url"}]])
def test_parse_entry_without_any_image(
    api: dict[str, object], thumbnails: object
) -> None:
    del api["cover_image"]

    post = devto.parse_entry(entry(media_thumbnail=thumbnails))

    assert post.image_url is None
    assert post.image_alt == "API title"


def test_parse_entry_reads_the_series(
    monkeypatch: pytest.MonkeyPatch, api: dict[str, object]
) -> None:
    api.update(collection_id=42, id=10)
    monkeypatch.setattr(
        devto, "fetch_series_title", lambda user, series: f"{user}/{series}"
    )
    monkeypatch.setattr(
        devto, "calculate_series_order", lambda user, series, article_id: article_id
    )

    post = devto.parse_entry(entry())

    assert post.series_title == "author/42"
    assert post.series_order == 10


def test_parse_entry_skips_the_series_order_without_an_article_id(
    monkeypatch: pytest.MonkeyPatch, api: dict[str, object]
) -> None:
    api.update(collection_id=42)
    monkeypatch.setattr(devto, "fetch_series_title", lambda user, series: "Series")

    post = devto.parse_entry(entry())

    assert post.series_title == "Series"
    assert post.series_order is None


def test_parse_entry_uses_the_url_key_when_there_is_no_link(
    api: dict[str, object],
) -> None:
    post = devto.parse_entry(entry(link=None, url="https://dev.to/author/other-1"))

    assert post.original_url == "https://dev.to/author/other-1"


@pytest.mark.parametrize(
    ("overrides", "message"),
    [
        ({"link": None}, "missing the original URL"),
        ({"link": "https://dev.to/author"}, "Could not extract article ID"),
        ({"published": None}, "missing a publish date"),
    ],
)
def test_parse_entry_rejects_unusable_entries(
    api: dict[str, object], overrides: dict[str, object], message: str
) -> None:
    with pytest.raises(ValueError, match=message):
        devto.parse_entry(entry(**overrides))


def test_parse_entry_requires_markdown(api: dict[str, object]) -> None:
    api["body_markdown"] = "   "

    with pytest.raises(ValueError, match="does not contain markdown"):
        devto.parse_entry(entry())


def test_fetch_posts_leaves_out_skipped_slugs(
    monkeypatch: pytest.MonkeyPatch, api: dict[str, object]
) -> None:
    skipped = entry(title="Skipped", link=f"https://dev.to/author/{SKIPPED_SLUG}")
    monkeypatch.setattr(feedparser, "parse", lambda _url: feed_result(skipped, entry()))

    posts = devto.fetch_posts("https://dev.to/feed")

    assert [post.title for post in posts] == ["Dev post"]


def test_fetch_posts_names_the_source_in_errors(
    monkeypatch: pytest.MonkeyPatch,
    api: dict[str, object],
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(feedparser, "parse", lambda _url: feed_result(entry(link=None)))

    assert devto.fetch_posts("https://dev.to/feed") == []
    assert "Skipping Dev.to entry 'Dev post'" in capsys.readouterr().out
