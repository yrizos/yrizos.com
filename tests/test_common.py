from pathlib import Path
from types import SimpleNamespace
from typing import Self

import pytest
import requests

from scripts import common
from tests.helpers import FakeResponse


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (True, "true"),
        (False, "false"),
        (3, "3"),
        (1.5, "1.5"),
        ("plain", '"plain"'),
        ('say "hi"', '"say \\"hi\\""'),
        ("back\\slash", '"back\\\\slash"'),
        ("café", '"café"'),
        (["a", "b"], '["a", "b"]'),
        (("a",), '["a"]'),
        ([], "[]"),
    ],
)
def test_toml_value_keeps_unicode_by_default(value: object, expected: str) -> None:
    assert common.toml_value(value) == expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("café", '"caf\\u00e9"'),
        (["é", "b"], '["\\u00e9", "b"]'),
        ('say "hi"', '"say \\"hi\\""'),
        ("new\nline", '"new\\nline"'),
        (True, "true"),
        (3, "3"),
    ],
)
def test_toml_value_ascii_quoting(value: object, expected: str) -> None:
    assert common.toml_value(value, common.quote_toml_ascii) == expected


def test_render_front_matter_fences_fields_in_order() -> None:
    fields = {"title": "T", "draft": False, "count": 2, "tags": ("a", "b")}

    assert common.render_front_matter(fields) == (
        '+++\ntitle = "T"\ndraft = false\ncount = 2\ntags = ["a", "b"]\n+++'
    )


def test_render_front_matter_uses_the_given_quoting() -> None:
    assert common.render_front_matter({"title": "é"}, common.quote_toml_ascii) == (
        '+++\ntitle = "\\u00e9"\n+++'
    )


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://example.com/a.png", "slug.png"),
        ("https://example.com/a.JPEG", "slug.jpeg"),
        ("https://example.com/a.webp?size=large", "slug.webp"),
        ("https://example.com/a.gif#frag", "slug.gif"),
        ("https://example.com/a.svg", "slug.jpg"),
        ("https://example.com/a.tar.gz", "slug.jpg"),
        ("https://example.com/no-extension", "slug.jpg"),
        ("", "slug.jpg"),
    ],
)
def test_image_filename_keeps_known_extensions(url: str, expected: str) -> None:
    assert common.image_filename("slug", url) == expected


@pytest.fixture
def session(monkeypatch: pytest.MonkeyPatch) -> SimpleNamespace:
    """Replace requests.Session, recording each request and serving `status`."""
    state = SimpleNamespace(calls=[], status=200)

    class FakeSession:
        def __init__(self) -> None:
            self.headers: dict[str, str] = {}

        def __enter__(self) -> Self:
            return self

        def __exit__(self, *_exc: object) -> None:
            return None

        def get(self, url: str, timeout: int) -> FakeResponse:
            state.calls.append(
                {"url": url, "timeout": timeout, "headers": dict(self.headers)}
            )
            return FakeResponse(status_code=state.status, content=b"image-bytes")

    monkeypatch.setattr(requests, "Session", FakeSession)
    return state


def test_download_image_writes_the_file_and_creates_parents(
    tmp_path: Path, session: SimpleNamespace
) -> None:
    target = tmp_path / "nested" / "cover.png"

    common.download_image("https://example.com/cover.png", target)

    assert target.read_bytes() == b"image-bytes"
    assert session.calls == [
        {
            "url": "https://example.com/cover.png",
            "timeout": 30,
            "headers": common.BROWSER_HEADERS,
        }
    ]


def test_download_image_sends_the_referer_for_a_matching_host(
    tmp_path: Path, session: SimpleNamespace
) -> None:
    referers = {
        "example.com": "https://example.com/",
        "other.com": "https://other.com/",
    }

    common.download_image("https://cdn.example.com/a.png", tmp_path / "a.png", referers)

    assert session.calls[0]["headers"]["Referer"] == "https://example.com/"


def test_download_image_sends_no_referer_without_a_match(
    tmp_path: Path, session: SimpleNamespace
) -> None:
    common.download_image(
        "https://elsewhere.net/a.png", tmp_path / "a.png", {"example.com": "https://x/"}
    )

    assert "Referer" not in session.calls[0]["headers"]


def test_download_image_raises_on_http_errors_without_writing(
    tmp_path: Path, session: SimpleNamespace
) -> None:
    session.status = 404
    target = tmp_path / "a.png"

    with pytest.raises(requests.HTTPError):
        common.download_image("https://example.com/a.png", target)

    assert not target.exists()
