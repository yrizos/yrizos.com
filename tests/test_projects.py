import json
from pathlib import Path

import pytest
import requests

from scripts import __main__ as cli
from scripts import projects
from scripts.common import ScriptError
from tests.helpers import FakeResponse

KATAS_URL = "https://l.example/katas.json"


def rss(*items: str) -> str:
    return f'<?xml version="1.0"?><rss version="2.0" xmlns:kata="https://architectural-katas.yrizos.com/"><channel><title>t</title>{"".join(items)}</channel></rss>'


def item(title: str, link: str, date: str, description: str, extra: str = "") -> str:
    return f"<item><title>{title}</title><link>{link}</link><pubDate>{date}</pubDate>{extra}<description>{description}</description></item>"


def kata(number: int, title: str) -> dict[str, object]:
    return {
        "number": number,
        "slug": f"{number:03d}",
        "url": f"https://l.example/katas/{number:03d}/",
        "title": title,
        "behavior": f"{title} behavior",
        "date": "2026-03-21",
        "trigger": f"{title} trigger.",
        "steps": ["First step", "Second step"],
        "principle": f"{title} principle.",
        "examples": [{"story": "long"}],
    }


EVENTS = rss(
    item(
        "FOSSCOMM 2026",
        "https://a.example/events/fosscomm-2026/",
        "Sun, 01 Nov 2026 17:00:00 +0200",
        "&lt;p&gt;The &lt;a href='x'&gt;Greek&lt;/a&gt; summit.&lt;/p&gt;&lt;p&gt;Second.&lt;/p&gt;",
        "<kata:venue>University of West Attica</kata:venue><kata:city>Athens</kata:city>",
    ),
    item(
        "Open Conf 2026",
        "https://a.example/events/open-conf-2026/",
        "Sat, 21 Nov 2026 11:35:00 +0200",
        "&lt;p&gt;Athens.&lt;/p&gt;",
    ),
)
KATAS = [kata(9, "The Debt Sentence"), kata(1, "Assumption Inventory")]


def serve_katas(monkeypatch: pytest.MonkeyPatch, response: FakeResponse) -> list[str]:
    urls: list[str] = []

    def get(url: str, timeout: int) -> FakeResponse:
        urls.append(url)
        return response

    monkeypatch.setattr(projects.requests, "get", get)
    return urls


def test_fetch_projects_saves_one_data_file_per_project(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    urls = serve_katas(monkeypatch, FakeResponse(payload=KATAS))

    projects.fetch_projects(EVENTS, KATAS_URL, tmp_path)

    events = json.loads((tmp_path / "architectural_katas.json").read_text())
    katas = json.loads((tmp_path / "leadership_katas.json").read_text())
    assert urls == [KATAS_URL]
    assert events == [
        {
            "title": "Open Conf 2026",
            "date": "2026-11-21",
            "venue": "",
            "city": "",
            "description": "Athens.",
            "url": "https://a.example/events/open-conf-2026/",
        },
        {
            "title": "FOSSCOMM 2026",
            "date": "2026-11-01",
            "venue": "University of West Attica",
            "city": "Athens",
            "description": "The Greek summit.",
            "url": "https://a.example/events/fosscomm-2026/",
        },
    ]
    assert katas == [
        {
            "title": "Assumption Inventory",
            "behavior": "Assumption Inventory behavior",
            "trigger": "Assumption Inventory trigger.",
            "steps": ["First step", "Second step"],
            "principle": "Assumption Inventory principle.",
            "url": "https://l.example/katas/001/",
        },
        {
            "title": "The Debt Sentence",
            "behavior": "The Debt Sentence behavior",
            "trigger": "The Debt Sentence trigger.",
            "steps": ["First step", "Second step"],
            "principle": "The Debt Sentence principle.",
            "url": "https://l.example/katas/009/",
        },
    ]


def test_fetch_projects_is_stable_across_runs(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    serve_katas(monkeypatch, FakeResponse(payload=KATAS))
    projects.fetch_projects(EVENTS, KATAS_URL, tmp_path)
    first = [
        (tmp_path / n).read_bytes()
        for n in ("architectural_katas.json", "leadership_katas.json")
    ]
    projects.fetch_projects(EVENTS, KATAS_URL, tmp_path)

    assert [
        (tmp_path / n).read_bytes()
        for n in ("architectural_katas.json", "leadership_katas.json")
    ] == first


@pytest.mark.parametrize("feed", ["<rss><channel>", rss()])
def test_fetch_projects_fails_on_a_broken_or_empty_events_feed(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, feed: str
) -> None:
    serve_katas(monkeypatch, FakeResponse(payload=KATAS))

    with pytest.raises(ScriptError):
        projects.fetch_projects(feed, KATAS_URL, tmp_path)

    assert not (tmp_path / "leadership_katas.json").exists()


@pytest.mark.parametrize(
    "response",
    [
        FakeResponse(status_code=500),
        FakeResponse(payload=ValueError("not json")),
        FakeResponse(payload=[]),
        FakeResponse(payload=[{"title": "No steps"}]),
    ],
)
def test_fetch_projects_fails_on_a_broken_or_empty_katas_feed(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, response: FakeResponse
) -> None:
    serve_katas(monkeypatch, response)

    with pytest.raises(ScriptError):
        projects.fetch_projects(EVENTS, KATAS_URL, tmp_path)

    assert not (tmp_path / "architectural_katas.json").exists()


def test_fetch_projects_fails_when_the_katas_feed_is_unreachable(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    def get(url: str, timeout: int) -> FakeResponse:
        raise requests.ConnectionError("down")

    monkeypatch.setattr(projects.requests, "get", get)

    with pytest.raises(ScriptError):
        projects.fetch_projects(EVENTS, KATAS_URL, tmp_path)


def test_projects_command_exits_non_zero_on_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail() -> None:
        raise ScriptError("down")

    monkeypatch.setattr(projects, "fetch_projects", fail)

    assert cli.main(["projects"]) == 1
