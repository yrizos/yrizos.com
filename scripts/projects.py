"""Save the project mini sites' feeds as Hugo data files."""

import json
import pathlib
from collections.abc import Callable

import feedparser
import requests
from bs4 import BeautifulSoup

from .common import BLOG_DIR, DOWNLOAD_TIMEOUT, ScriptError, console
from .posts.feed import Entry, parse_publish_date

DATA_DIR = BLOG_DIR / "data"
EVENTS_FEED = "https://architectural-katas.yrizos.com/events/index.xml"
KATAS_FEED = "https://leadership-katas.yrizos.com/katas.json"
KATA_FIELDS = ("title", "behavior", "trigger", "steps", "principle", "url")


def first_paragraph(html: str) -> str:
    """Return the text of the first paragraph in an HTML snippet."""
    soup = BeautifulSoup(html, "html.parser")
    node = soup.find("p") or soup
    return " ".join(node.get_text().split())


def parse_event(entry: Entry) -> dict[str, str]:
    title = entry["title"]
    date = parse_publish_date(entry.get("published"), None, title)
    return {
        "title": title,
        "date": date.date().isoformat(),
        "venue": entry.get("kata_venue", ""),
        "city": entry.get("kata_city", ""),
        "description": first_paragraph(entry.get("summary") or ""),
        "url": entry["link"],
    }


def read_feed(
    feed_url: str, parse_entry: Callable[[Entry], dict[str, str]]
) -> list[dict[str, str]]:
    """Parse every entry of an RSS feed, failing on a broken feed or entry."""
    parsed = feedparser.parse(feed_url)
    if parsed.bozo:
        raise ScriptError(f"Failed to parse {feed_url}: {parsed.bozo_exception}")
    if not parsed.entries:
        raise ScriptError(f"{feed_url} has no entries.")
    try:
        return [parse_entry(entry) for entry in parsed.entries]
    except (KeyError, ValueError) as err:
        raise ScriptError(f"Bad entry in {feed_url}: {err}") from err


def read_katas(feed_url: str) -> list[dict[str, object]]:
    """Read every whole kata from the JSON feed, failing on a broken feed or kata."""
    try:
        response = requests.get(feed_url, timeout=DOWNLOAD_TIMEOUT)
        response.raise_for_status()
        katas = response.json()
        if not katas:
            raise ScriptError(f"{feed_url} has no katas.")
        return [{field: kata[field] for field in KATA_FIELDS} for kata in katas]
    except (requests.RequestException, ValueError, KeyError, TypeError) as err:
        raise ScriptError(f"Failed to read {feed_url}: {err}") from err


def write_data(path: pathlib.Path, items: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(items, indent=2, ensure_ascii=False) + "\n")
    console.print(f"Saved {len(items)} items to {path.name}")


def fetch_projects(
    events_feed: str = EVENTS_FEED,
    katas_feed: str = KATAS_FEED,
    data_dir: pathlib.Path = DATA_DIR,
) -> None:
    """Save workshop events newest first and katas in URL order."""
    events = sorted(
        read_feed(events_feed, parse_event), key=lambda e: e["date"], reverse=True
    )
    katas = sorted(read_katas(katas_feed), key=lambda k: str(k["url"]))
    write_data(data_dir / "architectural_katas.json", events)
    write_data(data_dir / "leadership_katas.json", katas)
