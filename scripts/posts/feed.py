"""Feed handling shared by the Medium and Dev.to importers."""

import re
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.parse import urlsplit, urlunsplit

import feedparser

from ..common import ScriptError, console
from .model import BlogPost

type Entry = Mapping[str, Any]


def slugify(title: str) -> str:
    """Convert a title into a filesystem-friendly slug."""
    normalized = re.sub(r"[^\w\s-]", "", title, flags=re.UNICODE)
    collapsed = re.sub(r"[\s_-]+", "-", normalized.strip().lower())
    return collapsed or "post"


def extract_tags(entry: Entry) -> tuple[str, ...]:
    """Return the entry's unique tag terms in their original order."""
    terms = (str(tag.get("term") or "").strip() for tag in entry.get("tags", []))
    return tuple(dict.fromkeys(term for term in terms if term))


def clean_url(url: str) -> str:
    """Remove query and fragment components from a URL."""
    split = urlsplit(url)
    return urlunsplit((split.scheme, split.netloc, split.path, "", ""))


def parse_publish_date(
    raw_value: str | None, fallback: str | None, title: str
) -> datetime:
    """Parse an RFC 2822 publication date to UTC, assuming UTC when naive."""
    value = raw_value or fallback
    if not value:
        raise ValueError(f"Post '{title}' is missing a publish date.")
    parsed = parsedate_to_datetime(value)
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def fetch_feed(
    feed_url: str,
    *,
    source: str,
    parse_entry: Callable[[Entry], BlogPost],
    skip: Callable[[Entry], bool] | None = None,
) -> list[BlogPost]:
    """Parse a feed into posts, reporting and skipping entries that cannot be parsed.

    Raises ScriptError when the feed itself cannot be parsed.
    """
    parsed = feedparser.parse(feed_url)
    if parsed.bozo:
        raise ScriptError(f"Failed to parse {source} feed: {parsed.bozo_exception}")

    posts: list[BlogPost] = []
    for entry in parsed.entries:
        title = entry.get("title")
        if not title:
            console.print("Skipping entry without a title.", style="error")
            continue
        if skip and skip(entry):
            continue
        try:
            posts.append(parse_entry(entry))
        except ValueError as err:
            console.print(f"Skipping {source} entry '{title}': {err}", style="error")
    return posts
