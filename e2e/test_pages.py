"""Structure checks per page type. Content is discovered from the build, never hardcoded."""

import json
import re
import tomllib
import xml.etree.ElementTree as ET
from datetime import datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlparse

import pytest
from playwright.sync_api import expect

from sitefiles import BASE, CONTENT, PATHS, POSTS, SITE, TALKS, html_of, visit

CANONICAL_TEXT = {
    "dev.to": "dev.to/yrizos",
    "medium.com": "medium.com/@yrizos",
    "www.medium.com": "medium.com/@yrizos",
    "www.starttech.vc": "Starttech Ventures Blog",
    "blog.talentlms.io": "TalentLMS Engineering Blog",
}
CONFIG = Path("blog/config/_default/config.toml")
CATEGORIES = ["currently-reading", "non-fiction", "fiction"]
CC_BY = "https://creativecommons.org/licenses/by/4.0/"
MAIN_NAV = "Main"
# Short names that render_codeblock.html must map to a readable label.
UNMAPPED_LANGUAGES = {"js", "ts", "py", "sh", "bash", "zsh", "yml", "console"}


def _read_json(path: str):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _dates(locator) -> list[datetime]:
    raw = locator.evaluate_all("els => els.map(e => e.getAttribute('datetime'))")
    return [datetime.fromisoformat(value) for value in raw]


def _hrefs(locator) -> list[str]:
    return locator.evaluate_all("els => els.map(e => e.getAttribute('href'))")


def _site_title(page) -> str:
    return page.locator(".site-name").inner_text().strip()


def _json_ld(path: str) -> dict[str, dict]:
    """The JSON-LD objects of a built page, keyed by @type."""
    blocks = re.findall(r'<script type="?application/ld\+json"?>(.*?)</script>', html_of(path), re.S)
    return {data["@type"]: data for data in map(json.loads, blocks)}


def _check_article_json_ld(page, path: str, title: str, date_selector: str) -> None:
    article = _json_ld(path)["BlogPosting"]
    assert article["headline"] == title
    assert article["url"] == page.url
    published = page.locator(date_selector).get_attribute("datetime")
    assert datetime.fromisoformat(article["datePublished"]) == datetime.fromisoformat(published)


# Layout shared by every page


def test_navigation(page):
    visit(page, "/")

    nav = page.get_by_role("navigation", name=MAIN_NAV).get_by_role("link")
    assert nav.all_inner_texts() == ["Home", "Writing", "Reading", "About"]
    assert _hrefs(nav) == ["/", "/writing/", "/reading/", "/about/"]
    assert page.locator(".site-name").get_attribute("href") == "/"
    assert page.locator(".site-name").inner_text().strip() == "Yannis Rizos"
    assert page.get_by_role("navigation", name=MAIN_NAV).locator(".site-name").count() == 0


@pytest.mark.parametrize(
    "path,label,aria_current",
    [
        ("/", "Home", "page"),
        ("/writing/", "Writing", "page"),
        (POSTS[0], "Writing", "true"),
        (TALKS[0], "Writing", "true"),
        ("/reading/", "Reading", "page"),
        ("/about/", "About", "page"),
    ],
)
def test_current_menu_item(page, path, label, aria_current):
    visit(page, path)

    current = page.get_by_role("navigation", name=MAIN_NAV).locator("a[aria-current]")
    expect(current).to_have_count(1)
    expect(current).to_have_text(label)
    expect(current).to_have_attribute("aria-current", aria_current)


def test_aside_comes_after_main_with_projects_and_elsewhere(page):
    visit(page, "/")

    aside = page.locator("aside.site-aside")
    assert aside.locator(".label").all_text_contents() == ["Projects", "Elsewhere"]
    labels = aside.locator("a").all_inner_texts()
    assert labels == [
        "Architectural Katas Workshop",
        "Leadership Micro Katas",
        "Hackathons",
        "LinkedIn",
        "GitHub",
        "Medium",
        "Goodreads",
    ]
    assert _hrefs(aside.locator("a").filter(has_not_text=re.compile("LinkedIn|GitHub|Medium|Goodreads"))) == [
        "/projects/#architectural-katas-workshop",
        "/projects/#leadership-micro-katas",
        "/projects/#hackathons",
    ]
    assert aside.locator('a[href^="/projects/"][target]').count() == 0
    external = aside.locator('a[href^="https://"]')
    for i in range(external.count()):
        assert external.nth(i).get_attribute("target") == "_blank"
        assert "noopener" in external.nth(i).get_attribute("rel")
    assert aside.evaluate("a => a.compareDocumentPosition(document.querySelector('main')) & Node.DOCUMENT_POSITION_PRECEDING") != 0
    assert page.locator("footer").count() == 0


# Home


def test_home(page):
    visit(page, "/")

    assert page.title() == f"{_site_title(page)} | Dad | Coder | Reader | Gamer"
    assert page.locator("main .label").all_text_contents() == ["Latest", "Recent writing"]

    hero = page.locator(".home-latest h1 a")
    expect(hero).not_to_be_empty()
    hero_href = hero.get_attribute("href")
    assert hero_href in set(POSTS) | set(TALKS)
    assert page.locator(".home-latest .more-link").get_attribute("href") == hero_href

    listed = _hrefs(page.locator(".posts-list-item h3 a"))
    limit = tomllib.loads(CONFIG.read_text(encoding="utf-8"))["params"]["recentPostsLimit"]
    assert 0 < len(listed) <= limit
    assert hero_href not in listed
    dates = _dates(page.locator(".posts-list-item time[datetime]"))
    assert dates == sorted(dates, reverse=True)
    assert _dates(page.locator(".home-latest time[datetime]"))[0] >= dates[0]

    assert page.locator(".home-recent .more-link").get_attribute("href") == "/writing/"
    assert page.locator("main h1").count() == 1
    feed = page.locator('link[rel="alternate"][type="application/rss+xml"]')
    assert feed.get_attribute("href") == f"{BASE}/feed.xml"

    structured = _json_ld("/")
    assert structured["WebSite"]["url"] == f"{BASE}/"
    assert structured["Person"]["name"] == _site_title(page)
    assert structured["Person"]["sameAs"]


def _assert_h2_anchors(page, scope):
    headings = page.locator(f"{scope} h2")
    for i in range(headings.count()):
        heading = headings.nth(i)
        assert heading.get_attribute("id")
        link = heading.locator("a.label-anchor")
        assert link.get_attribute("href") == f"#{heading.get_attribute('id')}"
        text = heading.text_content().strip().removesuffix("#").strip()
        assert link.get_attribute("aria-label") == f"Link to {text}"


# Lists


def test_writing_list_merges_posts_and_talks_by_year(page):
    visit(page, "/writing/")

    expect(page.locator("h1.section-posts-title")).to_have_text("Writing")

    sections = page.locator(".posts-list-section")
    years = []
    for i in range(sections.count()):
        section = sections.nth(i)
        title = section.locator(".posts-list-title")
        year = int(title.get_attribute("id"))
        years.append(year)
        assert title.locator("a.label-anchor").get_attribute("href") == f"#{year}"
        dates = _dates(section.locator("time[datetime]"))
        assert dates
        assert all(d.year == year for d in dates)
        assert dates == sorted(dates, reverse=True)
    assert years == sorted(years, reverse=True)

    listed = set(_hrefs(page.locator(".posts-list-item h3 a")))
    assert listed == set(POSTS) | set(TALKS)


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

    assert len(_dates(page.locator("header.post-header time.post-meta__date"))) == 1
    assert re.fullmatch(r"\d+ min read", page.locator(".post-meta__reading").inner_text().strip())
    assert page.locator(".post-content").inner_text().strip()
    _assert_h2_anchors(page, ".post-content")

    license_link = page.locator(".post-license a")
    assert license_link.get_attribute("href") == CC_BY
    assert license_link.inner_text().strip() == "CC BY 4.0"

    assert page.locator("header.post-header a.label").get_attribute("href") == "/writing/"

    cover = page.locator("img.post-cover-img")
    if cover.count():
        assert cover.get_attribute("alt")

    external = page.locator('.post-content a[href^="http"]:not([href^="' + BASE + '"])')
    for i in range(external.count()):
        link = external.nth(i)
        assert link.get_attribute("target") == "_blank", link.get_attribute("href")
        assert "noopener" in link.get_attribute("rel"), link.get_attribute("href")

    internal = page.locator(f'.post-content a[href^="/"], .post-content a[href^="{BASE}"]')
    for i in range(internal.count()):
        assert internal.nth(i).get_attribute("target") is None, internal.nth(i).get_attribute("href")

    assert page.locator('script[src*="glide"]').count() == 0

    _check_article_json_ld(page, path, title, "header.post-header time.post-meta__date")

    _check_canonical_notice(page, ".post-original-notice")
    _check_series(page, title)
    _check_rendered_markdown(page)


def _check_rendered_markdown(page) -> None:
    """Output of the code block, table and image render hooks inside post content."""
    for figure in page.locator(".post-content figure.code").all():
        assert figure.locator("pre").count() == 1
        head = figure.locator(".code-head")
        if head.count():
            label, file = head.locator(".label"), head.locator(".code-file")
            assert label.count() or file.count(), "empty code caption"
            if label.count():
                assert label.inner_text().strip().lower() not in UNMAPPED_LANGUAGES

    for scroller in page.locator(".post-content .table-scroll").all():
        assert scroller.get_attribute("tabindex") == "0"
        assert scroller.locator("table").count() == 1

    for picture in page.locator(".post-content picture").all():
        assert picture.locator('source[type="image/webp"]').count() == 1
        image = picture.locator("img")
        assert image.get_attribute("width") and image.get_attribute("height")
        assert image.get_attribute("loading") == "lazy"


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
    assert nav.locator("h2").text_content().startswith("Series:")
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

    assert len(_dates(page.locator(".talk-header time.talk-meta__date"))) == 1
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

    _check_article_json_ld(page, path, title, ".talk-header time.talk-meta__date")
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
    assert viewer.locator("[data-slide-counter]").inner_text() == f"1 of {count}"
    assert viewer.locator(".slide-viewer-arrow").count() == 2
    assert f"{count} slides" in page.locator(".talk-header .talk-meta").inner_text()

    assert page.locator('link[rel="stylesheet"][href*="glide.core"]').count() == 1
    assert page.locator('link[rel="stylesheet"][href*="glide.theme"]').count() == 0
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

    expect(page.locator("h1")).to_have_text("Reading")
    assert page.locator("main .label").all_text_contents() == ["Currently reading#", "Recommendations - Non Fiction#", "Recommendations - Fiction#"]
    for category in CATEGORIES:
        assert page.locator(f"h2.label#{category} a.label-anchor").get_attribute("href") == f"#{category}"
    items = page.locator(".book-item")
    titles = items.locator('meta[itemprop="name"]').evaluate_all("els => els.map(e => e.content)")
    assert len(titles) == len(set(titles)) == items.count()
    assert set(titles) == set(expected)

    keys = [(CATEGORIES.index(expected[t]["category"]), int(expected[t].get("order", 1000)), t) for t in titles]
    assert keys == sorted(keys)

    for i, title in enumerate(titles):
        book, item = expected[title], items.nth(i)
        author = book.get("author", "")
        assert item.get_attribute("itemtype") == "https://schema.org/Book"
        link = item.locator("a.book-link")
        assert link.get_attribute("href") == book["goodreads_url"]
        assert link.get_attribute("target") == "_blank"
        assert item.locator(".book-title").inner_text().strip() == title.split(": ")[0]
        if author:
            assert item.locator(".book-author").inner_text().strip() == author
            assert item.locator('meta[itemprop="author"]').get_attribute("content") == author
        else:
            assert item.locator(".book-author").count() == 0
        cover = item.locator("img.book-cover-img")
        assert cover.get_attribute("alt") == ""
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
    _assert_h2_anchors(page, ".page-content")


def test_projects(page):
    visit(page, "/projects/")

    content = page.locator(".page-content")
    assert content.locator("h2").evaluate_all("els => els.map(e => e.id)") == [
        "architectural-katas-workshop",
        "leadership-micro-katas",
        "hackathons",
    ]
    _assert_h2_anchors(page, ".page-content")

    events = _read_json("blog/data/architectural_katas.json") + _read_json("blog/data/hackathons.json")
    cards = content.locator("a.project-card--split")
    assert cards.locator(".project-card-title").all_inner_texts() == [e["title"] for e in events]
    assert _hrefs(cards) == [e["url"] for e in events]
    assert content.locator(".project-cards > li").count() == 0
    assert cards.locator("time").evaluate_all("els => els.map(e => e.getAttribute('datetime'))") == [e["date"] for e in events]
    for i, event in enumerate(events):
        assert cards.nth(i).locator(".project-card-description").inner_text().strip()
        if "end_date" in event:
            assert "–" in cards.nth(i).locator("time").inner_text()
        place = [part for part in (event["venue"], event["city"]) if part]
        venue = cards.nth(i).locator(".project-card-heading .project-card-venue")
        assert venue.all_inner_texts() == place

    katas = _read_json("blog/data/leadership_katas.json")
    assert content.locator(".random-kata-item").count() == len(katas)
    first = content.locator(".random-kata-item").first
    assert first.get_attribute("href") == katas[0]["url"]
    for text in [katas[0]["title"], katas[0]["behavior"], katas[0]["trigger"], katas[0]["principle"]]:
        assert text in first.inner_text()
    assert first.locator(".random-kata-steps li").count() == len(katas[0]["steps"])
    for href in ["https://architectural-katas.yrizos.com/", "https://leadership-katas.yrizos.com/",
                 "/writing/leadership-micro-katas/", "https://github.com/yrizos/leadership-micro-katas"]:
        assert content.locator(f'a[href="{href}"]').count() == 1


def test_404_page(page):
    visit(page, "/404.html")

    assert page.locator("body.not-found-page").count() == 1
    expect(page.locator("h1.not-found__code")).to_have_text("404")
    expect(page.locator("p.not-found__title")).to_have_text("Not Found")
    assert page.locator("header.site-header").count() == 0
    assert page.locator('meta[name="robots"]').get_attribute("content") == "noindex"
    assert page.locator('link[rel="canonical"]').count() == 0
    avatar = page.locator("img.not-found__avatar")
    assert avatar.get_attribute("alt")
    page.wait_for_function("document.querySelector('.not-found__avatar').naturalWidth > 0")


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


def test_llms_txt():
    text = (SITE / "llms.txt").read_text(encoding="utf-8")
    assert text.startswith("# Yannis Rizos\n")
    for path in ["/about/", "/projects/", "/reading/", *POSTS, *TALKS]:
        assert f"]({BASE}{path})" in text


def test_sitemap_excludes_the_404_page():
    assert "/404.html" not in PATHS
    assert (SITE / "404.html").is_file()


@pytest.mark.parametrize("path", [p for p in POSTS if re.search(r"<pre class=\"?mermaid", html_of(p))])
def test_post_renders_mermaid_diagrams(page, path):
    visit(page, path)

    diagrams = page.locator("pre.mermaid")
    for i in range(diagrams.count()):
        expect(diagrams.nth(i).locator("svg")).to_have_count(1)
        expect(diagrams.nth(i)).not_to_contain_text("Syntax error")
