import pathlib
from datetime import UTC, date, datetime
from pathlib import Path

import pytest
import requests

from scripts.common import console
from scripts.posts import importer
from scripts.posts.importer import Decision
from scripts.posts.model import BlogPost
from tests.helpers import make_post


def test_blog_post_defaults() -> None:
    post = make_post()

    assert post.tags == ()
    assert post.image_url is None
    assert post.image_alt == ""
    assert post.series_title is None
    assert post.series_order is None


def test_front_matter_with_every_field() -> None:
    post = make_post(
        title="Example title",
        tags=("python", "testing"),
        image_alt="Cover photo",
        series_title="Series Title",
        series_order=3,
    )

    front_matter = importer.build_front_matter(
        post, pathlib.Path("images/writing/example-title.png")
    )

    assert front_matter == (
        "+++\n"
        'title = "Example title"\n'
        'date = "2024-01-02T00:00:00+00:00"\n'
        "draft = false\n"
        'type = "posts"\n'
        'canonical_url = "https://example.com/post"\n'
        'image = "images/writing/example-title.png"\n'
        'imageAlt = "Cover photo"\n'
        'tags = ["python", "testing"]\n'
        'series_title = "Series Title"\n'
        "series_order = 3\n"
        "+++"
    )


def test_front_matter_leaves_out_empty_optional_fields() -> None:
    front_matter = importer.build_front_matter(make_post(series_order=0), None)

    assert front_matter == (
        "+++\n"
        'title = "Example"\n'
        'date = "2024-01-02T00:00:00+00:00"\n'
        "draft = false\n"
        'type = "posts"\n'
        'canonical_url = "https://example.com/post"\n'
        "+++"
    )


def test_front_matter_escapes_non_ascii_text() -> None:
    front_matter = importer.build_front_matter(make_post(title='Café "quoted"'), None)

    assert 'title = "Caf\\u00e9 \\"quoted\\""' in front_matter


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("a \r\nb  \r\n\r\nc\t\n\n\n", "a\nb  \n\nc\n"),
        ("no newline", "no newline\n"),
        ("old mac\rline", "old mac\nline\n"),
        ("one space \nline", "one space\nline\n"),
        ("hard break   \nline", "hard break  \nline\n"),
        ("", "\n"),
    ],
)
def test_normalize_markdown(raw: str, expected: str) -> None:
    assert importer.normalize_markdown(raw) == expected


@pytest.fixture
def downloads(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, Path]]:
    calls: list[tuple[str, Path]] = []

    def fake_download(
        url: str, destination: Path, referers: dict[str, str] | None = None
    ) -> None:
        assert referers == importer.IMAGE_REFERERS
        calls.append((url, destination))
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(b"image-bytes")

    monkeypatch.setattr(importer, "download_image", fake_download)
    return calls


def test_write_post_saves_the_post_and_its_image(
    tmp_path: Path, downloads: list[tuple[str, Path]]
) -> None:
    post = make_post(
        markdown_body="# Header\n\ntext",
        image_url="https://example.com/cover.png",
        image_alt="Example cover",
    )

    importer.write_post(post, tmp_path / "posts", tmp_path / "images")

    assert downloads == [
        ("https://example.com/cover.png", tmp_path / "images/example.png")
    ]
    rendered = (tmp_path / "posts" / "example.md").read_text(encoding="utf-8")
    assert 'image = "images/writing/example.png"' in rendered
    assert rendered.endswith("+++\n\n# Header\n\ntext\n")


def test_write_post_downloads_body_images_and_links_the_copies(
    tmp_path: Path, downloads: list[tuple[str, Path]]
) -> None:
    cdn = "https://cdn-images-1.medium.com/max/900/0*abc.png"
    other = "https://example.com/two.jpg"
    body = f"![one]({cdn})\n\n![two]({other})\n\n![again]({cdn})\n\n[link](https://example.com)"

    importer.write_post(
        make_post(markdown_body=body), tmp_path / "posts", tmp_path / "images"
    )

    assert downloads == [
        (cdn, tmp_path / "images/example-1.png"),
        (other, tmp_path / "images/example-2.jpg"),
    ]
    rendered = (tmp_path / "posts" / "example.md").read_text(encoding="utf-8")
    assert rendered.endswith(
        "![one](/images/writing/example-1.png)\n\n"
        "![two](/images/writing/example-2.jpg)\n\n"
        "![again](/images/writing/example-1.png)\n\n"
        "[link](https://example.com)\n"
    )


def test_write_post_without_an_image_downloads_nothing(
    tmp_path: Path, downloads: list[tuple[str, Path]]
) -> None:
    importer.write_post(make_post(), tmp_path / "posts", tmp_path / "images")

    assert downloads == []
    assert "image" not in (tmp_path / "posts" / "example.md").read_text(
        encoding="utf-8"
    )


def test_write_post_normalizes_line_endings(
    tmp_path: Path, downloads: list[tuple[str, Path]]
) -> None:
    importer.write_post(
        make_post(markdown_body="one  \r\ntwo\r\n"),
        tmp_path / "posts",
        tmp_path / "images",
    )

    body = (
        (tmp_path / "posts" / "example.md")
        .read_text(encoding="utf-8")
        .split("+++\n\n")[1]
    )
    assert body == "one  \ntwo\n"


def answers(monkeypatch: pytest.MonkeyPatch, *replies: str) -> None:
    iterator = iter(replies)
    monkeypatch.setattr(console, "input", lambda *_args, **_kwargs: next(iterator))


@pytest.mark.parametrize(
    ("reply", "expected"),
    [
        ("yes", Decision.YES),
        ("Y", Decision.YES),
        (" no ", Decision.NO),
        ("n", Decision.NO),
        ("EXIT", Decision.EXIT),
        ("e", Decision.EXIT),
    ],
)
def test_prompt_for_post_understands_each_answer(
    monkeypatch: pytest.MonkeyPatch, reply: str, expected: Decision
) -> None:
    answers(monkeypatch, reply)

    assert importer.prompt_for_post(make_post()) == expected


def test_prompt_for_post_repeats_until_the_answer_is_understood(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    answers(monkeypatch, "maybe", "", "yes")

    assert importer.prompt_for_post(make_post()) is Decision.YES
    assert capsys.readouterr().out.count("Please answer with") == 2


def test_prompt_for_post_shows_the_post(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    answers(monkeypatch, "no")

    importer.prompt_for_post(make_post(title="Shown title"))

    printed = capsys.readouterr().out
    assert "Shown title" in printed
    assert "Published: 2024-01-02" in printed
    assert "URL: https://example.com/post" in printed


def posts_named(*titles: str) -> list[BlogPost]:
    return [make_post(title=title, slug=title.lower()) for title in titles]


def test_process_posts_writes_only_accepted_posts_and_stops_on_exit(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    written = []
    monkeypatch.setattr(importer, "write_post", lambda post: written.append(post.title))
    answers(monkeypatch, "yes", "no", "exit")

    importer.process_posts(posts_named("One", "Two", "Three", "Four"))

    assert written == ["One"]
    printed = capsys.readouterr().out
    assert "Saved: One" in printed
    assert "Skipping: Two" in printed
    assert "Four" not in printed


def test_process_posts_reports_failures_and_carries_on(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    written = []

    def write(post: BlogPost) -> None:
        if post.title == "One":
            raise requests.ConnectionError("image host is down")
        written.append(post.title)

    monkeypatch.setattr(importer, "write_post", write)
    answers(monkeypatch, "yes", "yes")

    importer.process_posts(posts_named("One", "Two"))

    assert written == ["Two"]
    printed = capsys.readouterr().out
    assert "Failed to save 'One': image host is down" in printed
    assert "Saved: Two" in printed


def test_run_processes_the_fetched_posts(monkeypatch: pytest.MonkeyPatch) -> None:
    processed = []
    monkeypatch.setattr(
        importer, "process_posts", lambda posts, assume_yes: processed.extend(posts)
    )

    importer.run(lambda url: posts_named(url), "Feed")

    assert [post.title for post in processed] == ["Feed"]


def dated_posts() -> list[BlogPost]:
    return [
        make_post(title=f"Day {day}", date=datetime(2024, 1, day, 15, tzinfo=UTC))
        for day in (1, 2, 3)
    ]


def test_run_without_a_cutoff_processes_every_post(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    processed = []
    monkeypatch.setattr(
        importer, "process_posts", lambda posts, assume_yes: processed.extend(posts)
    )

    importer.run(lambda url: dated_posts(), "feed")

    assert [post.title for post in processed] == ["Day 1", "Day 2", "Day 3"]


def test_run_with_a_cutoff_keeps_posts_from_that_day_onwards(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    processed = []
    monkeypatch.setattr(
        importer, "process_posts", lambda posts, assume_yes: processed.extend(posts)
    )

    importer.run(lambda url: dated_posts(), "feed", since=date(2024, 1, 2))

    assert [post.title for post in processed] == ["Day 2", "Day 3"]


def test_run_reports_when_the_cutoff_leaves_nothing(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(
        importer, "process_posts", lambda posts, assume_yes: pytest.fail("called")
    )

    importer.run(lambda url: dated_posts(), "feed", since=date(2025, 1, 1))

    assert "No posts found to process." in capsys.readouterr().out


def test_run_reports_when_there_is_nothing_to_import(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(
        importer, "process_posts", lambda posts, assume_yes: pytest.fail("called")
    )

    importer.run(lambda url: [], "https://example.com/feed")

    assert "No posts found to process." in capsys.readouterr().out


def never_ask(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        console, "input", lambda *_args, **_kwargs: pytest.fail("asked a question")
    )


def test_process_posts_with_assume_yes_writes_every_post_without_asking(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    written = []
    monkeypatch.setattr(importer, "write_post", lambda post: written.append(post.title))
    never_ask(monkeypatch)

    importer.process_posts(posts_named("One", "Two", "Three"), assume_yes=True)

    assert written == ["One", "Two", "Three"]
    printed = capsys.readouterr().out
    assert "Saved: Three" in printed
    assert "Import this post?" not in printed


def test_process_posts_with_assume_yes_still_carries_on_after_a_failure(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    written = []

    def write(post: BlogPost) -> None:
        if post.title == "One":
            raise OSError("disk full")
        written.append(post.title)

    monkeypatch.setattr(importer, "write_post", write)
    never_ask(monkeypatch)

    importer.process_posts(posts_named("One", "Two"), assume_yes=True)

    assert written == ["Two"]
    assert "Failed to save 'One': disk full" in capsys.readouterr().out


@pytest.mark.parametrize("assume_yes", [True, False])
def test_run_passes_assume_yes_on(
    monkeypatch: pytest.MonkeyPatch, assume_yes: bool
) -> None:
    received = []
    monkeypatch.setattr(
        importer,
        "process_posts",
        lambda posts, assume_yes: received.append(assume_yes),
    )

    importer.run(lambda url: posts_named("One"), "feed", assume_yes=assume_yes)

    assert received == [assume_yes]
