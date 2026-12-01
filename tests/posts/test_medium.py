from datetime import UTC, datetime

import feedparser
import pytest
from bs4 import BeautifulSoup

from scripts.posts import medium
from tests.helpers import feed_result


def soup(html: str) -> BeautifulSoup:
    return BeautifulSoup(html, "html.parser")


@pytest.mark.parametrize(
    ("html", "expected"),
    [
        ("<h1>A</h1><h3>B</h3><h2>C</h2>", "<h2>A</h2><h4>B</h4><h3>C</h3>"),
        ("<h2>Only</h2>", "<h2>Only</h2>"),
        ("<h4>x</h4><h5>y</h5>", "<h2>x</h2><h3>y</h3>"),
        ("<h1>1</h1><h6>6</h6>", "<h2>1</h2><h6>6</h6>"),
        ("<p>no headings</p>", "<p>no headings</p>"),
    ],
)
def test_normalize_headings_makes_the_top_level_h2(html: str, expected: str) -> None:
    document = soup(html)

    medium.normalize_headings(document)

    assert str(document) == expected


def test_remove_quote_emphasis_unwraps_italics_in_blockquotes_only() -> None:
    tree = soup(
        "<blockquote><em>Quoted</em> and <i>more</i></blockquote><p><em>Kept</em></p>"
    )

    medium.remove_quote_emphasis(tree)

    assert str(tree) == "<blockquote>Quoted and more</blockquote><p><em>Kept</em></p>"


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://medium.com/_/stat?event=1", True),
        ("HTTPS://MEDIUM.COM/_/STAT", True),
        ("https://cdn.example.com/x.jpg", False),
    ],
)
def test_is_tracking_image(url: str, expected: bool) -> None:
    assert medium.is_tracking_image(url) is expected


def test_pop_first_image_skips_tracking_and_removes_what_it_visits() -> None:
    document = soup(
        '<img src="https://medium.com/_/stat"><img alt="no src">'
        '<img src="https://cdn.example.com/a.jpg" alt="Cover">'
        '<img src="https://cdn.example.com/b.jpg">'
    )

    assert medium.pop_first_image(document) == (
        "https://cdn.example.com/a.jpg",
        "Cover",
    )
    assert str(document) == '<img src="https://cdn.example.com/b.jpg"/>'


def test_pop_first_image_without_images() -> None:
    assert medium.pop_first_image(soup("<p>text</p>")) == (None, "")


def test_remove_tracking_images_keeps_real_images() -> None:
    document = soup(
        '<img src="https://medium.com/_/stat"><img alt="no src">'
        '<img src="https://cdn.example.com/x.jpg">'
    )

    medium.remove_tracking_images(document)

    assert str(document) == '<img src="https://cdn.example.com/x.jpg"/>'


def test_extract_original_metadata_reads_and_removes_the_line() -> None:
    document = soup(
        '<p>Originally published at <a href="https://example.com/o?x=1#f">story</a>'
        " on January 2, 2024</p><p>keep me</p>"
    )

    url, date = medium.extract_original_metadata(document)

    assert url == "https://example.com/o"
    assert date == datetime(2024, 1, 2, tzinfo=UTC)
    assert str(document) == "<p>keep me</p>"


def test_extract_original_metadata_ignores_an_unparseable_date() -> None:
    document = soup(
        '<p>Originally published at <a href="https://example.com/o">s</a> on Foo 99, 2024</p>'
    )

    assert medium.extract_original_metadata(document) == ("https://example.com/o", None)


def test_extract_original_metadata_without_a_link() -> None:
    document = soup("<p>Originally published at nowhere on January 2, 2024</p>")

    assert medium.extract_original_metadata(document) == (
        None,
        datetime(2024, 1, 2, tzinfo=UTC),
    )


def test_extract_original_metadata_without_the_line_changes_nothing() -> None:
    document = soup("<p>Nothing here</p>")

    assert medium.extract_original_metadata(document) == (None, None)
    assert str(document) == "<p>Nothing here</p>"


ARTICLE = (
    "<article><h1>Heading</h1>"
    "<p>Hello <em>world</em>, <i>again</i> and <strong>bold</strong>.</p>"
    '<p>Originally published at <a href="https://example.com/original?x=1">story</a>'
    " on January 2, 2024</p>"
    '<img src="https://medium.com/_/stat?z">'
    '<img src="https://cdn.example.com/cover.jpg" alt="Cover"></article>'
)


def entry(**overrides: object) -> dict[str, object]:
    return {
        "title": "A Great Post!",
        "published": "Mon, 01 Jan 2024 00:00:00 +0000",
        "link": "https://example.com/post?utm=1",
        "content": [{"value": ARTICLE}],
        "tags": [{"term": "python"}, {"term": "python"}, {"term": "testing"}],
    } | overrides


def test_parse_entry_builds_a_post_from_the_article() -> None:
    post = medium.parse_entry(entry())

    assert post.title == "A Great Post!"
    assert post.slug == "a-great-post"
    assert post.original_url == "https://example.com/original"
    assert post.date == datetime(2024, 1, 2, tzinfo=UTC)
    assert post.image_url == "https://cdn.example.com/cover.jpg"
    assert post.image_alt == "Cover"
    assert post.tags == ("python", "testing")
    assert post.markdown_body == ("## Heading\n\nHello _world_, _again_ and **bold**.")


def test_parse_entry_uses_the_feed_link_and_date_without_an_original_line() -> None:
    post = medium.parse_entry(entry(content=[{"value": "<p>Text</p>"}]))

    assert post.original_url == "https://example.com/post"
    assert post.date == datetime(2024, 1, 1, tzinfo=UTC)
    assert post.image_url is None
    assert post.image_alt == ""
    assert post.markdown_body == "Text"


def test_parse_entry_falls_back_to_the_summary() -> None:
    post = medium.parse_entry(entry(content=None, summary="<p>Just <b>text</b></p>"))

    assert post.markdown_body == "Just **text**"


def test_parse_entry_uses_the_updated_date_when_not_published() -> None:
    post = medium.parse_entry(
        entry(
            published=None,
            updated="Tue, 02 Jan 2024 00:00:00 +0000",
            content=[{"value": "<p>x</p>"}],
        )
    )

    assert post.date == datetime(2024, 1, 2, tzinfo=UTC)


def test_parse_entry_requires_content() -> None:
    with pytest.raises(ValueError, match="does not contain HTML content"):
        medium.parse_entry(entry(content=None))


def test_parse_entry_ignores_the_summary_when_content_is_empty() -> None:
    with pytest.raises(ValueError, match="does not contain HTML content"):
        medium.parse_entry(entry(content=[{"value": ""}], summary="<p>unused</p>"))


def test_parse_entry_requires_a_url() -> None:
    with pytest.raises(ValueError, match="missing the original URL"):
        medium.parse_entry(entry(link=None, content=[{"value": "<p>x</p>"}]))


def test_parse_entry_requires_a_date() -> None:
    with pytest.raises(ValueError, match="missing a publish date"):
        medium.parse_entry(entry(published=None))


def test_fetch_posts_parses_the_feed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(feedparser, "parse", lambda _url: feed_result(entry()))

    posts = medium.fetch_posts("https://example.com/feed")

    assert [post.title for post in posts] == ["A Great Post!"]


def test_fetch_posts_names_the_source_in_errors(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(
        feedparser, "parse", lambda _url: feed_result(entry(content=None))
    )

    assert medium.fetch_posts("https://example.com/feed") == []
    assert "Skipping Medium entry 'A Great Post!'" in capsys.readouterr().out
