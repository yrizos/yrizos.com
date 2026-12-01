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


def _urls(page, selector: str, script: str) -> list[str]:
    return page.eval_on_selector_all(selector, f"els => els.map({script})")


@pytest.mark.parametrize("path", PATHS)
def test_page(page, path):
    visit(page, path)

    assert page.title().strip(), f"{path} has no title"
    assert page.locator("html").get_attribute("lang"), f"{path} has no html lang"
    assert page.locator('link[rel="canonical"]').count() == 1, f"{path} needs exactly one canonical link"
    assert page.locator("main").count() == 1, f"{path} needs exactly one main landmark"

    description = page.locator('meta[name="description"]').get_attribute("content")
    assert description and description.strip(), f"{path} has no meta description"
    assert page.locator('meta[property="og:url"]').get_attribute("content") == page.url
    assert page.locator('meta[property="og:title"]').get_attribute("content")
    assert page.locator('meta[name="twitter:card"]').get_attribute("content")

    for raw in _urls(page, 'script[type="application/ld+json"]', "e => e.textContent"):
        json.loads(raw)

    assert page.locator("img:not([alt])").count() == 0, f"{path} has images without an alt attribute"

    duplicates = page.evaluate(
        """() => {
            const seen = new Set();
            return [...document.querySelectorAll('[id]')].map(e => e.id).filter(id => seen.size === seen.add(id).size);
        }"""
    )
    assert not duplicates, f"{path} repeats ids: {duplicates}"

    referenced = (
        _urls(page, "img[src]", "e => e.currentSrc || e.src")
        + _urls(page, "source[srcset]", "e => new URL(e.srcset.split(' ')[0], document.baseURI).href")
        + _urls(page, "a[href], link[href]", "e => e.href")
        + _urls(page, 'meta[property="og:image"]', "e => e.content")
    )
    for url in referenced:
        url, _fragment = urldefrag(url)
        if url.startswith(BASE):
            assert _status(page, url) == 200, f"{path} references {url}"

    loaded = _urls(
        page,
        'script[src], link[rel~="stylesheet"], link[rel~="preload"], img[src], source[srcset]',
        "e => new URL(e.getAttribute('src') || e.getAttribute('href') || e.getAttribute('srcset').split(' ')[0], document.baseURI).href",
    )
    external = [url for url in loaded if not url.startswith(BASE) and url != ANALYTICS_SCRIPT]
    assert not external, f"{path} loads third-party assets: {external}"


def test_stylesheet_urls_are_local():
    css = next((SITE / "css").glob("main*.css")).read_text(encoding="utf-8")

    external = [u for u in re.findall(r"url\(([^)]+)\)", css) if re.match(r"""["']?(https?:)?//""", u)]
    assert not external, f"stylesheet loads third-party assets: {external}"
