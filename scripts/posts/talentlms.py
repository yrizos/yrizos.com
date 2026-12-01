"""TalentLMS engineering blog post parsing."""

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup, Tag

from .feed import (
    Entry,
    clean_url,
    extract_tags,
    fetch_feed,
    parse_publish_date,
    slugify,
)
from .medium import (
    UnderscoreEmConverter,
    normalize_headings,
    pop_first_image,
    remove_quote_emphasis,
)
from .model import BlogPost

DEFAULT_FEED = "https://blog.talentlms.io/authors/yrizos/feed.xml"


def remove_author_bio(soup: BeautifulSoup) -> None:
    """Remove the styled author box the blog puts above every post."""
    for paragraph in soup.find_all("p", style=True):
        if "border-left" in paragraph["style"]:
            paragraph.decompose()
            return


def absolutize_urls(soup: BeautifulSoup, base_url: str) -> None:
    """Turn site-relative links and image sources into absolute URLs."""
    for tag, attribute in (("a", "href"), ("img", "src")):
        for element in soup.find_all(tag, attrs={attribute: True}):
            element[attribute] = urljoin(base_url, element[attribute])


def mermaid_to_code_blocks(soup: BeautifulSoup) -> None:
    """Turn the blog's mermaid divs into code blocks marked as mermaid."""
    for div in soup.find_all("div", class_="mermaid"):
        code = soup.new_tag("code", attrs={"class": "language-mermaid"})
        code.string = div.get_text().strip()
        pre = soup.new_tag("pre")
        pre.append(code)
        div.replace_with(pre)


def code_language(pre: Tag) -> str:
    """Return the language from the code element's language-* class."""
    code = pre.find("code")
    for name in (code.get("class") if code else None) or []:
        if name.startswith("language-"):
            return name.removeprefix("language-")
    return ""


def join_broken_lines(soup: BeautifulSoup) -> None:
    """Replace newlines inside paragraph text with spaces, as a browser would."""
    for text in soup.find_all(string=True):
        if text.find_parent(["pre", "code"]) or "\n" not in text:
            continue
        joined = re.sub(r"\s*\n\s*", " ", text)
        if isinstance(text.previous_sibling, Tag) and joined[:2] in {" ,", " ."}:
            joined = joined[1:]
        text.replace_with(joined)


def parse_entry(entry: Entry) -> BlogPost:
    """Transform a TalentLMS feed entry into a BlogPost."""
    title: str = entry["title"]
    published = parse_publish_date(entry.get("published"), entry.get("updated"), title)

    link = entry.get("link")
    if not link:
        raise ValueError("Entry is missing the original URL.")
    if not entry.get("content"):
        raise ValueError("Entry does not contain HTML content.")

    # feedparser lists the media:description caption before content:encoded.
    body = max((part["value"] for part in entry["content"]), key=len)
    soup = BeautifulSoup(body, "html.parser")
    image_url, image_alt = pop_first_image(soup)
    remove_author_bio(soup)
    absolutize_urls(soup, link)
    normalize_headings(soup)
    remove_quote_emphasis(soup)
    mermaid_to_code_blocks(soup)
    join_broken_lines(soup)
    markdown_body = (
        UnderscoreEmConverter(heading_style="ATX", code_language_callback=code_language)
        .convert(str(soup))
        .strip()
    )

    return BlogPost(
        title=title,
        slug=slugify(title),
        date=published,
        original_url=clean_url(link),
        markdown_body=markdown_body,
        tags=tuple(slugify(tag) for tag in extract_tags(entry)),
        image_url=image_url,
        image_alt=image_alt,
    )


def fetch_posts(feed_url: str) -> list[BlogPost]:
    """Fetch TalentLMS posts from the feed."""
    return fetch_feed(feed_url, source="TalentLMS", parse_entry=parse_entry)
