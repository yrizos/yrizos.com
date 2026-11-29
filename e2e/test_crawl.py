"""Every page in the sitemap loads cleanly and everything it references resolves."""

import json
import re
from urllib.parse import urldefrag

import pytest

from sitefiles import BASE, PATHS, SITE, visit

# The one third-party script the site allows. The offline page fixture blocks it.
ANALYTICS_SCRIPT = "https://gc.zgo.at/count.js"

_status_cache: dict[str, int] = {}


def _status(page, url: str) -> int:
    if url not in _status_cache:
        _status_cache[url] = page.request.get(url).status
    return _status_cache[url]


def test_sitemap_lists_pages():
    assert "/" in PATHS
    assert len(PATHS) == len(set(PATHS))


@pytest.mark.parametrize("path", PATHS)
def test_page_loads_cleanly(page, path):
    visit(page, path)

    assert page.title().strip()
    assert page.locator("html").get_attribute("lang")
    assert page.locator('link[rel="canonical"]').count() == 1
    assert page.locator("main").count() == 1

    description = page.locator('meta[name="description"]').get_attribute("content")
    assert description and description.strip()
    assert page.locator('meta[property="og:url"]').get_attribute("content") == page.url
    assert page.locator('meta[property="og:title"]').get_attribute("content")
    assert page.locator('meta[name="twitter:card"]').get_attribute("content")

    for raw in page.eval_on_selector_all(
        'script[type="application/ld+json"]', "els => els.map(e => e.textContent)"
    ):
        json.loads(raw)


@pytest.mark.parametrize("path", PATHS)
def test_page_references_resolve(page, path):
    visit(page, path)

    images = page.eval_on_selector_all("img[src]", "els => els.map(e => e.currentSrc || e.src)")
    sources = page.eval_on_selector_all(
        "source[srcset]", "els => els.map(e => new URL(e.srcset.split(' ')[0], document.baseURI).href)"
    )
    links = page.eval_on_selector_all("a[href]", "els => els.map(e => e.href)")

    for url in images + sources + links:
        url, _fragment = urldefrag(url)
        if url.startswith(BASE):
            assert _status(page, url) == 200, f"{path} references {url}"


@pytest.mark.parametrize("path", PATHS)
def test_page_loads_only_local_assets(page, path):
    visit(page, path)

    urls = page.eval_on_selector_all(
        'script[src], link[rel~="stylesheet"], link[rel~="preload"], img[src], source[srcset]',
        "els => els.map(e => new URL(e.getAttribute('src') || e.getAttribute('href') || e.getAttribute('srcset').split(' ')[0], document.baseURI).href)",
    )

    external = [url for url in urls if not url.startswith(BASE) and url != ANALYTICS_SCRIPT]
    assert not external, f"{path} loads third-party assets: {external}"


def test_stylesheet_urls_are_local():
    css = next((SITE / "css").glob("main*.css")).read_text(encoding="utf-8")

    external = [u for u in re.findall(r"url\(([^)]+)\)", css) if re.match(r"""["']?(https?:)?//""", u)]
    assert not external, f"stylesheet loads third-party assets: {external}"
