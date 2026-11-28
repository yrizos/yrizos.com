from collections.abc import Callable
from datetime import date
from pathlib import Path

import pytest

from scripts import __main__ as cli
from scripts import slides
from scripts.books import shelves
from scripts.common import ScriptError
from scripts.posts import devto, importer, medium


@pytest.mark.parametrize(
    ("source", "fetch_posts", "default_feed"),
    [
        ("medium", medium.fetch_posts, medium.DEFAULT_FEED),
        ("devto", devto.fetch_posts, devto.DEFAULT_FEED),
    ],
)
def test_posts_runs_the_importer_with_the_sources_default_feed(
    monkeypatch: pytest.MonkeyPatch,
    source: str,
    fetch_posts: Callable[[str], list],
    default_feed: str,
) -> None:
    calls = []
    monkeypatch.setattr(
        importer,
        "run",
        lambda fetch, url, since, yes: calls.append((fetch, url, since, yes)),
    )

    assert cli.main(["posts", source]) == 0

    assert calls == [(fetch_posts, default_feed, None, False)]


def test_posts_accepts_a_feed_url(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = []
    monkeypatch.setattr(
        importer,
        "run",
        lambda fetch, url, since, yes: calls.append((fetch, url, since, yes)),
    )

    cli.main(["posts", "devto", "--feed-url", "https://example.com/feed"])

    assert calls == [(devto.fetch_posts, "https://example.com/feed", None, False)]


@pytest.mark.parametrize("source", ["medium", "devto"])
def test_posts_accepts_a_cutoff_date(
    monkeypatch: pytest.MonkeyPatch, source: str
) -> None:
    sinces = []
    monkeypatch.setattr(
        importer, "run", lambda fetch, url, since, yes: sinces.append(since)
    )

    cli.main(["posts", source, "--since", "2025-01-02"])

    assert sinces == [date(2025, 1, 2)]


@pytest.mark.parametrize("source", ["medium", "devto"])
def test_posts_accepts_yes(monkeypatch: pytest.MonkeyPatch, source: str) -> None:
    answers = []
    monkeypatch.setattr(
        importer, "run", lambda fetch, url, since, yes: answers.append(yes)
    )

    cli.main(["posts", source, "--yes"])

    assert answers == [True]


@pytest.mark.parametrize(
    ("name", "shelf"),
    [("favorites", shelves.FAVORITES), ("reading", shelves.CURRENTLY_READING)],
)
def test_books_syncs_the_named_shelf(
    monkeypatch: pytest.MonkeyPatch, name: str, shelf: shelves.Shelf
) -> None:
    synced = []
    monkeypatch.setattr(shelves, "sync", synced.append)

    assert cli.main(["books", name]) == 0

    assert synced == [shelf]


@pytest.mark.parametrize(
    "argv",
    [
        ["posts", "medium", "--since", "yesterday"],
        ["posts", "devto", "--since", "2025-13-01"],
    ],
)
def test_cutoff_must_be_an_iso_date(
    argv: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as raised:
        cli.main(argv)

    assert raised.value.code == 2
    assert "--since" in capsys.readouterr().err


def test_slides_resolves_paths_and_passes_options(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    calls = []

    def fake_pdf_to_images(
        pdf_path: Path, output_dir: Path, dpi: int, prefix: str | None
    ) -> int:
        calls.append((pdf_path, output_dir, dpi, prefix))
        return 1

    monkeypatch.setattr(slides, "pdf_to_images", fake_pdf_to_images)
    monkeypatch.chdir(tmp_path)

    cli.main(["slides", "deck.pdf", "-o", "out", "-d", "200", "-p", "talk"])

    assert calls == [
        ((tmp_path / "deck.pdf").resolve(), (tmp_path / "out").resolve(), 200, "talk")
    ]


def test_slides_defaults(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    calls = []

    def fake_pdf_to_images(
        pdf_path: Path, output_dir: Path, dpi: int, prefix: str | None
    ) -> int:
        calls.append((output_dir, dpi, prefix))
        return 1

    monkeypatch.setattr(slides, "pdf_to_images", fake_pdf_to_images)

    cli.main(["slides", str(tmp_path / "deck.pdf")])

    assert calls == [(slides.DEFAULT_OUTPUT_DIR.resolve(), slides.DEFAULT_DPI, None)]


def test_script_errors_print_a_message_and_exit_with_one(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def fail(fetch: object, url: str, since: date | None, yes: bool) -> None:
        raise ScriptError("feed is down")

    monkeypatch.setattr(importer, "run", fail)

    assert cli.main(["posts", "medium"]) == 1
    assert "Error: feed is down" in capsys.readouterr().out


@pytest.mark.parametrize(
    "argv", [[], ["posts"], ["books"], ["books", "unknown"], ["unknown"]]
)
def test_invalid_arguments_exit_with_usage_error(
    argv: list[str], capsys: pytest.CaptureFixture[str]
) -> None:
    with pytest.raises(SystemExit) as raised:
        cli.main(argv)

    assert raised.value.code == 2
    assert "usage:" in capsys.readouterr().err
