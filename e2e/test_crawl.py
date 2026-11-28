"""Every page in the sitemap loads cleanly and everything it references resolves."""

import json
from urllib.parse import urldefrag

import pytest

from sitefiles import BASE, PATHS, SITE, visit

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


def test_no_html_references_a_cdn():
    offenders = [
        str(p.relative_to(SITE))
        for p in SITE.rglob("*.html")
        if "jsdelivr" in p.read_text(encoding="utf-8", errors="ignore")
    ]
    assert not offenders, f"pages still reference cdn.jsdelivr.net: {offenders}"
