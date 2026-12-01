"""Medium-specific post parsing."""

import re
from datetime import UTC, datetime

from bs4 import BeautifulSoup
from markdownify import MarkdownConverter, abstract_inline_conversion

from .feed import (
    Entry,
    clean_url,
    extract_tags,
    fetch_feed,
    parse_publish_date,
    slugify,
)
from .model import BlogPost

DEFAULT_FEED = "https://medium.com/feed/@yrizos"

ORIGINAL_LINE_PATTERN = re.compile(r"Originally published at", re.IGNORECASE)
ORIGINAL_DATE_PATTERN = re.compile(
    r"on\s+([A-Za-z]+\s+\d{1,2},\s+\d{4})", re.IGNORECASE
)
TRACKING_IMAGE_PATTERNS = [re.compile(r"medium\.com/_/stat", re.IGNORECASE)]
HEADING_TAG = re.compile(r"^h[1-6]$")


class UnderscoreEmConverter(MarkdownConverter):
    """Emit _italic_ while keeping **bold**, which markdownify ties to one symbol."""

    convert_em = convert_i = abstract_inline_conversion(lambda self: "_")


def normalize_headings(soup: BeautifulSoup) -> None:
    """Shift headings so the highest-level one becomes H2, preserving hierarchy."""
    headings = soup.find_all(HEADING_TAG)
    if not headings:
        return
    offset = 2 - min(int(heading.name[1]) for heading in headings)
    for heading in headings:
        heading.name = f"h{min(max(int(heading.name[1]) + offset, 2), 6)}"


def remove_quote_emphasis(soup: BeautifulSoup) -> None:
    """Unwrap the italics Medium puts around the text of a blockquote."""
    for quote in soup.find_all("blockquote"):
        for emphasis in quote.find_all(["em", "i"]):
            emphasis.unwrap()


def is_tracking_image(url: str) -> bool:
    """Return True if the URL looks like a known tracking pixel."""
    return any(pattern.search(url) for pattern in TRACKING_IMAGE_PATTERNS)


def pop_first_image(soup: BeautifulSoup) -> tuple[str | None, str]:
    """Remove and return the first non-tracking image (URL, alt) from the body."""
    for img in soup.find_all("img"):
        src = img.get("src")
        alt = img.get("alt", "")
        img.decompose()
        if src and not is_tracking_image(src):
            return src, alt
    return None, ""


def remove_tracking_images(soup: BeautifulSoup) -> None:
    """Strip any remaining tracking or source-less images from the body."""
    for img in soup.find_all("img"):
        src = img.get("src")
        if not src or is_tracking_image(src):
            img.decompose()


def extract_original_metadata(
    soup: BeautifulSoup,
) -> tuple[str | None, datetime | None]:
    """Remove the "Originally published at" line, returning its URL and date."""
    for element in soup.find_all(["p", "div", "section"]):
        text = element.get_text(separator=" ", strip=True)
        if not ORIGINAL_LINE_PATTERN.search(text):
            continue
        anchor = element.find("a", href=True)
        href = anchor["href"] if anchor else None
        original_date: datetime | None = None
        if date_match := ORIGINAL_DATE_PATTERN.search(text):
            try:
                original_date = datetime.strptime(
                    date_match.group(1), "%B %d, %Y"
                ).replace(tzinfo=UTC)
            except ValueError:
                original_date = None
        element.decompose()
        return (clean_url(href) if href else None), original_date
    return None, None


def parse_entry(entry: Entry) -> BlogPost:
    """Transform a Medium feed entry into a BlogPost."""
    title: str = entry["title"]
    published = parse_publish_date(entry.get("published"), entry.get("updated"), title)

    if entry.get("content"):
        content_html = entry["content"][0]["value"]
    else:
        content_html = entry.get("summary")
    if not content_html:
        raise ValueError("Entry does not contain HTML content.")

    soup = BeautifulSoup(content_html, "html.parser")
    original_url, original_date = extract_original_metadata(soup)
    image_url, image_alt = pop_first_image(soup)
    remove_tracking_images(soup)
    normalize_headings(soup)
    remove_quote_emphasis(soup)
    markdown_body = (
        UnderscoreEmConverter(heading_style="ATX").convert(str(soup)).strip()
    )

    original_url = original_url or entry.get("link")
    if not original_url:
        raise ValueError("Entry is missing the original URL.")

    return BlogPost(
        title=title,
        slug=slugify(title),
        date=original_date or published,
        original_url=clean_url(original_url),
        markdown_body=markdown_body,
        tags=extract_tags(entry),
        image_url=image_url,
        image_alt=image_alt,
    )


def fetch_posts(feed_url: str) -> list[BlogPost]:
    """Fetch Medium posts from the RSS feed."""
    return fetch_feed(feed_url, source="Medium", parse_entry=parse_entry)
