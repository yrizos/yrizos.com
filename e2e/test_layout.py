"""Layout and design rules from the redesign spec, checked in a real browser and in the built CSS."""

import re

import pytest
from playwright.sync_api import expect

from sitefiles import PATHS, POSTS, SITE, TALKS, html_of, visit

WIDTHS = [1440, 1200, 1199, 1024, 896, 895, 834, 390, 320]
IMAGE_POST = next((p for p in POSTS if "post-cover-img" in html_of(p)), POSTS[0])
CODE_POST = next((p for p in POSTS if "<pre" in html_of(p)), POSTS[0])
TABLE_POST = next((p for p in POSTS if "table-scroll" in html_of(p)), POSTS[0])
PAGES = ["/", "/writing/", IMAGE_POST, CODE_POST, TABLE_POST, TALKS[0], "/reading/", "/about/", "/projects/"]
TOKENS = {"#FFFFFF", "#E5E1DB", "#D9D4CC", "#B5B0AA", "#918D89", "#211E1C", "#5F5952", "#6E1F27", "#4A1219"}


def _css() -> str:
    return next((SITE / "css").glob("main*.css")).read_text(encoding="utf-8")


def _box(page, selector: str) -> dict:
    return page.locator(selector).bounding_box()


@pytest.mark.parametrize("width", WIDTHS)
@pytest.mark.parametrize("path", PAGES)
def test_no_horizontal_scroll_and_shell_order(page, path, width):
    page.set_viewport_size({"width": width, "height": 900})
    visit(page, path)

    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    for link in page.get_by_role("navigation", name="Main").get_by_role("link").all():
        assert link.is_visible()

    header, main, aside = (_box(page, sel) for sel in ("header.site-header", "main", "aside.site-aside"))
    if width < 896:
        assert header["y"] < main["y"] < aside["y"]
        assert aside["y"] >= main["y"] + main["height"] - 1
    else:
        assert header["x"] == aside["x"] == 0
        assert main["x"] > header["x"]
        assert main["y"] == 0


def test_fonts_load_including_greek(page):
    visit(page, "/")
    page.wait_for_function("document.fonts.status === 'loaded'")

    assert page.evaluate("getComputedStyle(document.querySelector('.site')).fontFamily").startswith('"Source Sans 3"')
    assert page.evaluate("document.fonts.load('600 16px \"Source Sans 3\"', 'Ελλάδα').then(f => f.length > 0)")
    assert page.evaluate("document.fonts.check('16px \"Source Sans 3\"', 'Ελλάδα')")

    visit(page, CODE_POST)
    code_family = page.evaluate("getComputedStyle(document.querySelector('pre')).fontFamily")
    assert code_family.startswith('"Source Code Pro"')


def test_skip_link_is_first_focus_stop_and_moves_focus_to_main(page):
    visit(page, "/")
    skip_link = page.locator("a.skip-link")
    assert skip_link.get_attribute("href") == "#main"

    page.keyboard.press("Tab")

    expect(skip_link).to_be_focused()
    box = skip_link.bounding_box()
    assert box["x"] >= 0 and box["y"] >= 0

    page.keyboard.press("Enter")

    expect(page.locator("#main")).to_be_focused()


def test_stylesheet_follows_the_spec():
    css = _css()

    assert {c.upper() for c in re.findall(r"#[0-9a-fA-F]{3,8}\b", css)} <= TOKENS
    assert not re.search(r"rgba?\(|hsla?\(|gradient|box-shadow", css)
    assert "border-radius" not in re.sub(r"\.not-found__avatar\s*\{[^}]*\}", "", css)
    assert "prefers-color-scheme" not in css
    assert not re.search(r"[←→↗↘]", css)
    families = set(re.findall(r"font-family:\s*([^;}]+)", css))
    assert all(re.search(r"source (sans 3|code pro)|var\(--font-(text|mono)\)|inherit", f, re.I) for f in families)


@pytest.mark.parametrize("path", PATHS)
def test_markup_has_no_rules_or_arrows(path):
    html = html_of(path)

    assert "<hr" not in html
    assert not re.search(r"[←→↗↘]", html)
    assert "<br" not in re.search(r"<h1.*?</h1>", html, re.S).group(0)


def test_project_cards_respond_to_hover(page):
    visit(page, "/projects/")
    card = page.locator(".project-card").first
    title = card.locator(".project-card-title")
    style = "(el, prop) => getComputedStyle(el)[prop]"
    before = (card.evaluate(style, "backgroundColor"), title.evaluate(style, "color"))

    card.hover()

    assert card.evaluate(style, "backgroundColor") != before[0]
    assert title.evaluate(style, "color") != before[1]
    assert card.evaluate(style, "textDecorationLine") == "none"


@pytest.mark.parametrize("width", WIDTHS)
def test_event_cards_split_title_and_meta_left_text_right(page, width):
    page.set_viewport_size({"width": width, "height": 900})
    visit(page, "/projects/")
    card = page.locator(".project-card--split").first
    heading = card.locator(".project-card-heading").bounding_box()
    title = card.locator(".project-card-title").bounding_box()
    text = card.locator(".project-card-description").bounding_box()
    date = card.locator(".project-card-date").bounding_box()
    venue = card.locator(".project-card-venue").first.bounding_box()

    assert text["x"] >= heading["x"] + heading["width"]
    assert text["y"] == heading["y"]
    assert date["y"] - (title["y"] + title["height"]) > venue["y"] - (date["y"] + date["height"])


def test_event_cards_match_kata_typography(page):
    visit(page, "/projects/")
    card = page.locator(".project-card--split").first
    kata = page.locator(".random-kata-item").first
    size = "el => parseFloat(getComputedStyle(el).fontSize)"
    base = page.evaluate("parseFloat(getComputedStyle(document.documentElement).fontSize)")

    title = card.locator(".project-card-title")
    assert title.evaluate(size) == kata.locator(".project-card-title").evaluate(size)
    assert card.locator(".project-card-description").evaluate(size) == kata.locator(".project-card-description").first.evaluate(size)
    assert int(title.evaluate("el => getComputedStyle(el).fontWeight")) >= 600
    for selector in (".project-card-date", ".project-card-venue"):
        assert card.locator(selector).first.evaluate(size) < base


NO_IMAGE_POST = next((p for p in POSTS if "post-cover-img" not in html_of(p) and "post-series" not in html_of(p)), None)
SERIES_POST = next((p for p in POSTS if "post-series" in html_of(p)), None)
DATE_GAP_PATHS = ["/", IMAGE_POST, *[p for p in (NO_IMAGE_POST, SERIES_POST) if p]]


@pytest.mark.parametrize("width", WIDTHS)
@pytest.mark.parametrize("path", DATE_GAP_PATHS)
def test_gap_after_the_date_looks_the_same_everywhere(page, path, width):
    """Text starts below empty line-height space, so images and boxes get 0.5rem more box gap to look equally far."""
    page.set_viewport_size({"width": width, "height": 900})
    visit(page, path)

    gap =page.evaluate(
        """() => {
            const meta = document.querySelector('.home-latest .meta, .post-header .meta');
            const next = meta.nextElementSibling || meta.parentElement.nextElementSibling;
            const rem = parseFloat(getComputedStyle(document.documentElement).fontSize);
            const edge = next.matches(".post-cover, .post-series");
            return [next.getBoundingClientRect().top - meta.getBoundingClientRect().bottom, rem * (edge ? 2 : 1.5)];
        }"""
    )

    assert abs(gap[0] - gap[1]) <= 1
