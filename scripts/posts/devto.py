"""Dev.to-specific post parsing."""

import html
import re
from urllib.parse import urlsplit

import requests

from .feed import (
    Entry,
    clean_url,
    extract_tags,
    fetch_feed,
    parse_publish_date,
    slugify,
)
from .model import BlogPost

DEFAULT_FEED = "https://dev.to/feed/yrizos"
API_TIMEOUT = 30

SKIP_SLUGS = frozenset({"building-a-chess-game-with-python-and-openai-3knn"})
SERIES_TITLE_SUFFIX = re.compile(
    r"\s+Series['\N{RIGHT SINGLE QUOTATION MARK}]?\s+Articles\s*-\s*DEV Community.*$"
)


def _path_parts(url: str) -> list[str]:
    return [part for part in urlsplit(url).path.split("/") if part]


def extract_article_id(url: str) -> str | None:
    """Return the `username/slug` pair the Dev.to API expects, or None."""
    parts = _path_parts(url)
    return f"{parts[0]}/{parts[1]}" if len(parts) >= 2 else None


def extract_slug(entry: Entry) -> str | None:
    """Return the last path segment of the entry's link, or None."""
    parts = _path_parts(entry.get("link") or "")
    return parts[-1] if len(parts) >= 2 else None


def fetch_article(article_id: str) -> dict:
    """Fetch article data from the Dev.to API."""
    response = requests.get(
        f"https://dev.to/api/articles/{article_id}", timeout=API_TIMEOUT
    )
    response.raise_for_status()
    return response.json()


def fetch_series_title(username: str, collection_id: int) -> str | None:
    """Read the series title from the Dev.to series page, or None."""
    try:
        response = requests.get(
            f"https://dev.to/{username}/series/{collection_id}", timeout=API_TIMEOUT
        )
        response.raise_for_status()
    except requests.RequestException:
        return None

    match = re.search(r"<title>(.+?)</title>", response.text)
    if not match:
        return None
    return SERIES_TITLE_SUFFIX.sub("", html.unescape(match.group(1))).strip()


def calculate_series_order(
    username: str, collection_id: int, article_id: int
) -> int | None:
    """Return the article's 1-based position in its series by publish date."""
    try:
        response = requests.get(
            f"https://dev.to/api/articles?username={username}&per_page=1000",
            timeout=API_TIMEOUT,
        )
        response.raise_for_status()
        articles = response.json()
    except (requests.RequestException, ValueError):
        return None

    series = sorted(
        (a for a in articles if a.get("collection_id") == collection_id),
        key=lambda article: article.get("published_at", ""),
    )
    for position, article in enumerate(series, start=1):
        if article.get("id") == article_id:
            return position
    return None


def _normalize_tags(tag_list: object) -> tuple[str, ...]:
    """Accept the API's tag list as a comma-separated string or a list."""
    if isinstance(tag_list, str):
        return tuple(tag.strip() for tag in tag_list.split(",") if tag.strip())
    if isinstance(tag_list, list):
        return tuple(str(tag).strip() for tag in tag_list if tag)
    return ()


def _feed_thumbnail(entry: Entry) -> tuple[str | None, str]:
    """Return the feed's thumbnail (URL, alt) for articles without a cover image."""
    thumbnails = entry.get("media_thumbnail")
    if thumbnails and isinstance(thumbnails, list):
        thumbnail = thumbnails[0]
        if isinstance(thumbnail, dict) and thumbnail.get("url"):
            return thumbnail["url"], thumbnail.get("title", "")
    return None, ""


def parse_entry(entry: Entry) -> BlogPost:
    """Transform a Dev.to feed entry into a BlogPost using the Dev.to API."""
    title: str = entry["title"]
    published = parse_publish_date(entry.get("published"), entry.get("updated"), title)

    original_url = entry.get("link") or entry.get("url")
    if not original_url:
        raise ValueError("Entry is missing the original URL.")
    original_url = clean_url(original_url)

    article_id = extract_article_id(original_url)
    if not article_id:
        raise ValueError("Could not extract article ID from Dev.to URL.")

    data = fetch_article(article_id)
    markdown_body = data.get("body_markdown", "").strip()
    if not markdown_body:
        raise ValueError("Article does not contain markdown content.")

    image_url = data.get("cover_image")
    image_alt = data.get("title", "")
    if not image_url:
        thumbnail_url, thumbnail_alt = _feed_thumbnail(entry)
        if thumbnail_url:
            image_url, image_alt = thumbnail_url, thumbnail_alt

    series_title = None
    series_order = None
    if collection_id := data.get("collection_id"):
        username = article_id.split("/")[0]
        series_title = fetch_series_title(username, collection_id)
        if numeric_id := data.get("id"):
            series_order = calculate_series_order(username, collection_id, numeric_id)

    return BlogPost(
        title=title,
        slug=slugify(title),
        date=published,
        original_url=original_url,
        markdown_body=markdown_body,
        tags=_normalize_tags(data.get("tag_list", [])) or extract_tags(entry),
        image_url=image_url,
        image_alt=image_alt,
        series_title=series_title,
        series_order=series_order,
    )


def fetch_posts(feed_url: str) -> list[BlogPost]:
    """Fetch Dev.to posts from the RSS feed, leaving out the skipped slugs."""
    return fetch_feed(
        feed_url,
        source="Dev.to",
        parse_entry=parse_entry,
        skip=lambda entry: extract_slug(entry) in SKIP_SLUGS,
    )
