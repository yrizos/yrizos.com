"""Paths and page lists shared by the e2e tests, derived from the built site."""

import os
import re
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlparse

BASE = "http://localhost:8000"
SITE = Path(os.environ.get("E2E_SITE", ".cache/e2e/public"))
CONTENT = Path("blog/content")

SITEMAP_NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}


def sitemap_paths() -> list[str]:
    root = ET.parse(SITE / "sitemap.xml").getroot()
    return sorted(urlparse(loc.text.strip()).path for loc in root.findall(".//s:loc", SITEMAP_NS))


PATHS = sitemap_paths()
POSTS = [p for p in PATHS if re.fullmatch(r"/writing/[^/]+/", p)]
TALKS = [p for p in PATHS if re.fullmatch(r"/speaking/[^/]+/", p)]
TAG_TERMS = [p for p in PATHS if re.fullmatch(r"/tags/[^/]+/", p)]


def visit(page, path: str):
    response = page.goto(BASE + path)
    assert response is not None and response.status == 200, f"{path} returned {response and response.status}"
    return response


def html_of(path: str) -> str:
    """Raw built HTML of a page path such as /speaking/foo/."""
    return (SITE / path.strip("/") / "index.html").read_text(encoding="utf-8")
