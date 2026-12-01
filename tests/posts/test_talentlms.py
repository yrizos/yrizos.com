import feedparser
import pytest
from bs4 import BeautifulSoup

from scripts.posts import talentlms
from tests.helpers import feed_result

BODY = (
    '<img src="https://blog.talentlms.io/images/posts/x.png" alt="Cover alt" />'
    '<p style="padding: 1em; border-left: 4px solid #0066cc;"><strong>Author</strong></p>'
    '<p>Intro with <a href="/posts/other/">a link</a>.</p>'
    '<img src="/images/posts/x-1.png" alt="Body" />'
)


def entry(
    title: str = "A Post", link: str = "https://blog.talentlms.io/posts/a/"
) -> dict[str, object]:
    return {
        "title": title,
        "link": link,
        "published": "Mon, 30 Nov 2026 00:00:00 +0000",
        "content": [{"value": "Cover caption"}, {"value": BODY}],
    }


def test_remove_author_bio_removes_the_styled_box_only() -> None:
    soup = BeautifulSoup(BODY, "html.parser")

    talentlms.remove_author_bio(soup)

    assert "border-left" not in str(soup)
    assert "Intro" in str(soup)


def test_absolutize_urls_resolves_links_and_images() -> None:
    soup = BeautifulSoup(BODY, "html.parser")

    talentlms.absolutize_urls(soup, "https://blog.talentlms.io/posts/a/")

    assert 'href="https://blog.talentlms.io/posts/other/"' in str(soup)
    assert 'src="https://blog.talentlms.io/images/posts/x-1.png"' in str(soup)


def test_join_broken_lines_keeps_a_sentence_on_one_line() -> None:
    soup = BeautifulSoup(
        '<p>idea <a href="/x">in 1984</a>\n, <em>must-be</em> and\nmore</p>'
        "<pre>a\nb</pre>",
        "html.parser",
    )

    talentlms.join_broken_lines(soup)

    assert soup.p.get_text() == "idea in 1984, must-be and more"
    assert soup.pre.get_text() == "a\nb"


def test_parse_entry_fences_code_and_mermaid_with_their_language() -> None:
    body = (
        '<pre><code class="language-python" data-lang="python">'
        "<span>x = 1\n</span></code></pre>"
        '<div class="mermaid">\n  \n%%{init: {}}%%\nflowchart LR\n  A --> B\n</div>'
    )
    post = talentlms.parse_entry(
        {**entry(), "content": [{"value": "Cover caption"}, {"value": body}]}
    )

    assert "```python\nx = 1\n```" in post.markdown_body
    assert "```mermaid\n%%{init: {}}%%\nflowchart LR\n  A --> B\n```" in (
        post.markdown_body
    )


def test_parse_entry_takes_the_cover_and_drops_the_bio() -> None:
    post = talentlms.parse_entry(entry())

    assert post.image_url == "https://blog.talentlms.io/images/posts/x.png"
    assert post.image_alt == "Cover alt"
    assert post.original_url == "https://blog.talentlms.io/posts/a/"
    assert "Author" not in post.markdown_body
    assert "[a link](https://blog.talentlms.io/posts/other/)" in post.markdown_body
    assert "![Body](https://blog.talentlms.io/images/posts/x-1.png)" in (
        post.markdown_body
    )


def test_parse_entry_slugifies_tags() -> None:
    tags = [{"term": "Quality Assurance"}, {"term": "Engineering Culture"}]

    post = talentlms.parse_entry({**entry(), "tags": tags})

    assert post.tags == ("quality-assurance", "engineering-culture")


def test_parse_entry_requires_content() -> None:
    with pytest.raises(ValueError, match="HTML content"):
        talentlms.parse_entry({**entry(), "content": []})


def test_fetch_posts_returns_every_entry(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        feedparser,
        "parse",
        lambda _url: feed_result(entry("Old Post"), entry("New Post")),
    )

    posts = talentlms.fetch_posts("https://example.com/feed.xml")

    assert [post.title for post in posts] == ["Old Post", "New Post"]
