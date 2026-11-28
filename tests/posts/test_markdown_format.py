"""The format every imported post is written in, so a re-fetch never shows a formatting diff.

Italics are always `_italic_`, whichever source the post comes from.
"""

from datetime import UTC, datetime
from pathlib import Path

import pytest

from scripts.posts import devto, importer, medium
from tests.helpers import make_post

WRITING = sorted((Path(__file__).parents[2] / "blog/content/writing").glob("*.md"))


def medium_markdown(html: str) -> str:
    """Convert article HTML the way the Medium importer does."""
    entry = {
        "title": "Title",
        "published": "Mon, 01 Jan 2024 00:00:00 +0000",
        "link": "https://example.com/post",
        "content": [{"value": f"<article>{html}</article>"}],
    }
    return medium.parse_entry(entry).markdown_body


@pytest.mark.parametrize(
    ("html", "expected"),
    [
        ("<p>a <em>b</em> c</p>", "a _b_ c"),
        ("<p>a <i>b</i> c</p>", "a _b_ c"),
        ("<p>a <strong>b</strong> c</p>", "a **b** c"),
        ("<p>a <b>b</b> c</p>", "a **b** c"),
        ("<p><strong><em>both</em></strong></p>", "**_both_**"),
        (
            '<p>See <a href="https://example.com/book"><em>A Philosophy of Software Design</em></a> now.</p>',
            "See [_A Philosophy of Software Design_](https://example.com/book) now.",
        ),
        (
            "<blockquote><p><em>Estimation is not about the number.</em></p></blockquote>",
            "> _Estimation is not about the number._",
        ),
        ("<h1>An <em>important</em> day</h1>", "## An _important_ day"),
        (
            "<p>The <em>Nostromo</em>\N{NO-BREAK SPACE}crew</p>",
            "The _Nostromo_\N{NO-BREAK SPACE}crew",
        ),
        ("<p><em>One bloody character</em>.</p>", "_One bloody character_."),
    ],
)
def test_medium_italics_are_underscores_and_bold_is_double_asterisks(
    html: str, expected: str
) -> None:
    assert medium_markdown(html) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("*italic*", "_italic_"),
        ("a *b* c", "a _b_ c"),
        ("*one* and *two*", "_one_ and _two_"),
        ("> *quoted italic*", "> _quoted italic_"),
        (
            "[*A Philosophy*](https://example.com)",
            "[_A Philosophy_](https://example.com)",
        ),
        ("*Nostromo*\N{NO-BREAK SPACE}crew", "_Nostromo_\N{NO-BREAK SPACE}crew"),
        ("*see `code` here*", "_see `code` here_"),
        ("* *item italic*", "* _item italic_"),
        ("**bold** and *italic*", "**bold** and _italic_"),
        ("_already_", "_already_"),
    ],
)
def test_normalize_emphasis_rewrites_asterisk_italics(text: str, expected: str) -> None:
    assert importer.normalize_emphasis(text) == expected


@pytest.mark.parametrize(
    "text",
    [
        "**bold**",
        "***bold italic***",
        "* a bullet",
        "  * a nested bullet",
        "2 * 3 * 4",
        "5 * 3",
        "foo*bar*baz",
        r"\*not italic\*",
        "`*code*`",
        "`` `*` ``",
        "use `*args` and `**kwargs`",
        "an unmatched *star",
        "```\n*not italic*\n```",
        "```sh\nls *.md\n```",
        "~~~\n*not italic*\n~~~",
    ],
)
def test_normalize_emphasis_leaves_everything_else_alone(text: str) -> None:
    assert importer.normalize_emphasis(text) == text


def test_normalize_emphasis_resumes_after_a_code_block() -> None:
    text = "*before*\n\n```\n*inside*\n```\n\n*after*"

    assert (
        importer.normalize_emphasis(text) == "_before_\n\n```\n*inside*\n```\n\n_after_"
    )


def test_a_shorter_fence_does_not_close_a_longer_one() -> None:
    text = "````\n```\n*inside*\n````\n*outside*"

    assert importer.normalize_emphasis(text) == "````\n```\n*inside*\n````\n_outside_"


@pytest.mark.parametrize(
    "text",
    [
        "*a* **b** `*c*`\n\n```\n*d*\n```\n\n* e *f*\n",
        "> *quote*\n\n1. *one*\n2. two\n",
        "no emphasis at all",
        "",
    ],
)
def test_normalize_emphasis_is_idempotent(text: str) -> None:
    once = importer.normalize_emphasis(text)

    assert importer.normalize_emphasis(once) == once


def test_a_devto_post_is_written_with_underscore_italics(tmp_path: Path) -> None:
    body = (
        "Some *italic* and **bold** text.\n\n"
        "- a bullet with *emphasis*\n"
        "- another\n\n"
        "1. first\n2. second\n\n"
        "```sh\nls *.md\n```\n"
    )
    post = make_post(markdown_body=body, tags=("python",))

    importer.write_post(post, tmp_path / "posts", tmp_path / "images")

    written = (tmp_path / "posts" / "example.md").read_text(encoding="utf-8")
    assert written.endswith(
        "+++\n\n"
        "Some _italic_ and **bold** text.\n\n"
        "- a bullet with _emphasis_\n"
        "- another\n\n"
        "1. first\n2. second\n\n"
        "```sh\nls *.md\n```\n"
    )


def test_devto_markdown_is_kept_as_the_author_wrote_it(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    body = "Text with *italic*.\n\n1. one\n2. two\n\n```sh\ncargo run\n```"
    monkeypatch.setattr(
        devto,
        "fetch_article",
        lambda _article_id: {"body_markdown": f"  {body}\n", "cover_image": "c"},
    )
    entry = {
        "title": "Dev post",
        "published": "Mon, 01 Jan 2024 00:00:00 +0000",
        "link": "https://dev.to/author/dev-post-123",
    }

    assert devto.parse_entry(entry).markdown_body == body


def test_the_front_matter_is_not_touched_by_emphasis_rewriting(tmp_path: Path) -> None:
    post = make_post(
        title="A *starred* title",
        markdown_body="Body *text*",
        date=datetime(2024, 1, 2, tzinfo=UTC),
    )

    importer.write_post(post, tmp_path / "posts", tmp_path / "images")

    written = (tmp_path / "posts" / "example.md").read_text(encoding="utf-8")
    assert 'title = "A *starred* title"' in written
    assert written.endswith("Body _text_\n")


def body_of(path: Path) -> str:
    return path.read_text(encoding="utf-8").split("+++\n", 2)[2]


@pytest.mark.parametrize("path", WRITING, ids=lambda path: path.stem)
def test_no_committed_post_uses_asterisk_italics(path: Path) -> None:
    body = body_of(path)

    assert importer.normalize_emphasis(body) == body


@pytest.mark.parametrize("path", WRITING, ids=lambda path: path.stem)
def test_committed_posts_are_already_in_the_written_format(path: Path) -> None:
    text = path.read_text(encoding="utf-8")

    assert importer.normalize_markdown(text) == text
