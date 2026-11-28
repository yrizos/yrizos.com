"""Structure checks per page type. Content is discovered from the build, never hardcoded."""

import re
import tomllib
import xml.etree.ElementTree as ET
from datetime import datetime
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse

import pytest
from playwright.sync_api import expect

from sitefiles import BASE, CONTENT, PATHS, POSTS, SITE, TAG_TERMS, TALKS, visit

CANONICAL_TEXT = {
    "dev.to": "dev.to/yrizos",
    "medium.com": "medium.com/@yrizos",
    "www.medium.com": "medium.com/@yrizos",
    "www.starttech.vc": "www.starttech.vc/blog",
    "blog.talentlms.io": "blog.talentlms.io",
}
CC_BY = "https://creativecommons.org/licenses/by/4.0/"


def _dates(locator) -> list[datetime]:
    raw = locator.evaluate_all("els => els.map(e => e.getAttribute('datetime'))")
    return [datetime.fromisoformat(value) for value in raw]


def _hrefs(locator) -> list[str]:
    return locator.evaluate_all("els => els.map(e => e.getAttribute('href'))")


def _site_title(page) -> str:
    return page.locator(".site-title a").inner_text().strip()


# Layout shared by every page


@pytest.mark.parametrize("path", ["/", "/writing/", "/reading/", "/about/"])
def test_navigation(page, path):
    visit(page, path)

    nav = page.locator("nav.site-nav a")
    assert nav.all_inner_texts() == ["Home", "Writing", "Reading", "About"]
    assert _hrefs(nav) == ["/", "/writing/", "/reading/", "/about/"]
    assert page.locator(".site-title a").get_attribute("href") == "/"


@pytest.mark.parametrize("path", ["/", "/writing/", "/reading/", "/about/"])
def test_footer_social_links(page, path):
    visit(page, path)

    links = page.locator("footer.site-footer .social-icons a")
    labels = [links.nth(i).get_attribute("aria-label") for i in range(links.count())]
    assert set(labels) == {"LinkedIn", "GitHub", "Medium", "Goodreads"}
    for i in range(links.count()):
        assert links.nth(i).get_attribute("target") == "_blank"
        assert "noopener" in links.nth(i).get_attribute("rel")
        assert links.nth(i).get_attribute("href").startswith("https://")


# Home


def test_home(page):
    visit(page, "/")

    assert page.title() == _site_title(page)
    expect(page.locator(".hero h1")).not_to_be_empty()
    assert page.locator(".posts-list-title").inner_text() == "Recent posts"

    items = page.locator(".posts-list-item")
    assert items.count() > 0
    dates = _dates(page.locator(".posts-list-item time[datetime]"))
    assert dates == sorted(dates, reverse=True)

    assert page.locator(".all-posts-link a").get_attribute("href") == "/writing/"
    feed = page.locator('link[rel="alternate"][type="application/rss+xml"]')
    assert feed.get_attribute("href") == f"{BASE}/feed.xml"


# Lists


def test_writing_list_merges_posts_and_talks_by_year(page):
    visit(page, "/writing/")

    expect(page.locator("h1.section-posts-title")).to_have_text("All posts")

    sections = page.locator(".posts-list-section")
    years = []
    for i in range(sections.count()):
        section = sections.nth(i)
        year = int(section.locator(".posts-list-title").inner_text())
        years.append(year)
        dates = _dates(section.locator("time[datetime]"))
        assert dates
        assert all(d.year == year for d in dates)
        assert dates == sorted(dates, reverse=True)
    assert years == sorted(years, reverse=True)

    listed = set(_hrefs(page.locator(".posts-list-item h3 a")))
    assert listed == set(POSTS) | set(TALKS)


def test_speaking_list_has_only_talks(page):
    visit(page, "/speaking/")

    expect(page.locator("h1.section-posts-title")).to_have_text("All posts")
    assert set(_hrefs(page.locator(".posts-list-item h3 a"))) == set(TALKS)
    assert page.locator(".posts-list-item").count() == page.locator(".posts-list-item .talk-meta").count()


# Posts


@pytest.mark.parametrize("path", POSTS)
def test_post(page, path):
    visit(page, path)

    assert page.locator("article.post").count() == 1
    title = page.locator("h1.post-title").text_content().strip()
    assert title
    assert page.title() == f"{title} | {_site_title(page)}"
    assert page.locator('meta[property="og:title"]').get_attribute("content") == title
    assert page.locator('meta[property="og:type"]').get_attribute("content") == "article"

    _dates(page.locator("header.post-header time.post-meta__date"))
    assert re.fullmatch(r"\d+ min read", page.locator(".post-meta__reading").inner_text().strip())
    assert page.locator(".post-content").inner_text().strip()

    license_link = page.locator(".post-license a")
    assert license_link.get_attribute("href") == CC_BY
    assert license_link.inner_text().strip() == "CC BY 4.0"

    cover = page.locator("img.post-cover-img")
    if cover.count():
        assert cover.get_attribute("alt")

    assert page.locator('script[src*="glide"]').count() == 0

    _check_canonical_notice(page, ".post-original-notice")
    _check_series(page, title)


def _check_canonical_notice(page, selector: str) -> None:
    canonical = page.locator('link[rel="canonical"]').get_attribute("href")
    notice = page.locator(selector)
    if not notice.count():
        assert canonical == page.url
        return

    link = notice.locator("a")
    assert link.get_attribute("href") == canonical
    assert link.get_attribute("target") == "_blank"
    assert "noopener" in link.get_attribute("rel")
    host = urlparse(canonical).hostname
    assert link.inner_text().strip() == CANONICAL_TEXT.get(host, canonical)
    assert notice.inner_text().startswith("Originally published at")


def _check_series(page, title: str) -> None:
    nav = page.locator("nav.post-series")
    if not nav.count():
        return

    count = nav.locator("li.post-series-item").count()
    numbers = [int(n) for n in nav.locator(".post-series-number").all_inner_texts()]
    assert numbers == sorted(numbers)
    assert len(set(numbers)) == count
    assert nav.locator("h3").text_content().startswith("Series:")
    assert nav.locator(".post-series-item--current").count() == 1
    current = nav.locator('[aria-current="location"]')
    assert current.count() == 1
    assert current.inner_text().strip() == title
    assert nav.locator("a.post-series-link").count() == count - 1


# Talks


@pytest.mark.parametrize("path", TALKS)
def test_talk(page, path):
    visit(page, path)

    assert page.locator("article.talk").count() == 1
    title = page.locator(".talk-header h1").text_content().strip()
    assert page.title() == f"{title} | {_site_title(page)}"
    assert page.locator('meta[property="og:type"]').get_attribute("content") == "article"

    _dates(page.locator(".talk-header time.talk-meta__date"))
    event = page.locator(".talk-header .talk-meta__event")
    assert event.inner_text().strip()
    if event.evaluate("e => e.tagName") == "A":
        assert event.get_attribute("href").startswith("http")
        assert event.get_attribute("target") == "_blank"

    assert page.locator(".post-license a").get_attribute("href") == CC_BY

    pdf = page.locator(".talk-pdf-download__link")
    if pdf.count():
        assert pdf.get_attribute("href").endswith(".pdf")
        assert pdf.get_attribute("target") == "_blank"
        assert title in pdf.get_attribute("aria-label")

    _check_canonical_notice(page, ".post-original-notice")
    _check_slide_viewer(page)


def _check_slide_viewer(page) -> None:
    viewer = page.locator(".slide-viewer")
    glide_assets = page.locator('link[href*="glide"], script[src*="glide"]')
    if not viewer.count():
        assert glide_assets.count() == 0
        return

    count = int(viewer.get_attribute("data-slide-count"))
    assert count > 0
    assert viewer.locator(".glide__slide:not(.glide__slide--clone) img.slide-image").count() == count
    assert viewer.locator(".slide-viewer-bullet").count() == count
    assert viewer.locator(".slide-viewer-arrow").count() == 2

    assert page.locator('link[rel="stylesheet"][href*="glide.core"]').count() == 1
    assert page.locator('link[rel="stylesheet"][href*="glide.theme"]').count() == 1
    assert page.locator('script[src*="glide"]').count() == 1
    for i in range(glide_assets.count()):
        asset = glide_assets.nth(i)
        url = asset.get_attribute("href") or asset.get_attribute("src")
        assert url.startswith("/"), f"glide must be served from this site, got {url}"
        assert asset.get_attribute("integrity").startswith("sha")


# Reading


def _rendered_books() -> list[dict]:
    books = []
    for file in sorted((CONTENT / "reading").glob("*.md")):
        if file.name == "_index.md":
            continue
        front_matter = file.read_text(encoding="utf-8").split("+++")[1]
        book = tomllib.loads(front_matter)
        if not book.get("draft") and book.get("goodreads_url") and book.get("image"):
            books.append(book)
    return books


def test_reading_lists_every_book_in_order(page):
    expected = {book["title"]: book for book in _rendered_books()}
    assert expected, "no books found in blog/content/reading"
    visit(page, "/reading/")

    items = page.locator(".book-item")
    titles = [t.strip() for t in page.locator(".book-item .book-title").all_text_contents()]
    assert len(titles) == len(set(titles)) == items.count()
    assert set(titles) == set(expected)

    orders = [int(expected[t].get("order", 1000)) for t in titles]
    assert orders == sorted(orders)

    for i, title in enumerate(titles):
        book, item = expected[title], items.nth(i)
        author = book.get("author", "")
        assert item.get_attribute("itemtype") == "https://schema.org/Book"
        assert item.locator(".book-author").text_content().strip() == author
        cover = item.locator("img.book-cover-img")
        assert cover.get_attribute("alt") == f"Cover of the book {title} by {author}"
        isbn = item.locator('meta[itemprop="isbn"]')
        if book.get("isbn"):
            assert isbn.get_attribute("content") == str(book["isbn"])
        else:
            assert isbn.count() == 0


# Other pages


def test_about(page):
    visit(page, "/about/")

    assert page.locator("article.page h1.page-title").text_content().strip()
    assert page.locator(".page-content").inner_text().strip()


def test_404_page(page):
    visit(page, "/404.html")

    assert page.locator("body.not-found-page").count() == 1
    expect(page.locator("h1.not-found__title")).to_have_text("404 Not Found")
    assert page.locator("header.site-header, footer.site-footer").count() == 0
    avatar = page.locator("img.not-found__avatar")
    assert avatar.get_attribute("alt")
    page.wait_for_function("document.querySelector('.not-found__avatar').naturalWidth > 0")


@pytest.mark.skipif(not TAG_TERMS, reason="the site has no tags")
def test_tags_index_links_every_term(page):
    visit(page, "/tags/")

    assert page.locator("h1").text_content().strip()
    assert set(TAG_TERMS) <= set(_hrefs(page.locator("main h2 a")))


@pytest.mark.parametrize("path", TAG_TERMS)
def test_tag_term_lists_pages(page, path):
    visit(page, path)

    assert page.locator("h1").text_content().strip()
    links = _hrefs(page.locator("main h2 a"))
    assert links
    assert set(links) <= set(PATHS)


# Generated files


def test_feed():
    root = ET.parse(SITE / "feed.xml").getroot()
    assert root.tag == "rss"
    assert root.get("version") == "2.0"

    channel = root.find("channel")
    assert channel.findtext("title")
    atom_self = channel.find("{http://www.w3.org/2005/Atom}link")
    assert atom_self.get("href") == f"{BASE}/feed.xml"

    items = channel.findall("item")
    assert items
    content_tag = "{http://purl.org/rss/1.0/modules/content/}encoded"
    paths = []
    for item in items:
        link = item.findtext("link")
        assert link.startswith(BASE)
        assert item.findtext("guid") == link
        assert item.findtext("title")
        assert item.findtext("description")
        assert item.findtext(content_tag)
        paths.append(urlparse(link).path)

    assert set(paths) <= set(POSTS) | set(TALKS)
    dates = [parsedate_to_datetime(item.findtext("pubDate")) for item in items]
    assert dates == sorted(dates, reverse=True)


def test_feed_skips_rss_ignored_pages():
    ignored = []
    for section in ("writing", "speaking"):
        for file in (CONTENT / section).glob("*.md"):
            if re.search(r"^rss_ignore\s*[:=]\s*true", file.read_text(encoding="utf-8"), re.M):
                ignored.append(f"{BASE}/{section}/{file.stem}/")

    feed = (SITE / "feed.xml").read_text(encoding="utf-8")
    for url in ignored:
        assert url not in feed


def test_robots_txt():
    lines = (SITE / "robots.txt").read_text(encoding="utf-8").splitlines()
    assert "User-agent: *" in lines
    assert f"Sitemap: {BASE}/sitemap.xml" in lines


def test_humans_txt():
    text = (SITE / "humans.txt").read_text(encoding="utf-8")
    assert "/* TEAM */" in text
    assert "/* SITE */" in text
    assert f"URL: {BASE}/" in text


def test_sitemap_excludes_the_404_page():
    assert "/404.html" not in PATHS
    assert (SITE / "404.html").is_file()
