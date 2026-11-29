"""Behaviour of blog/themes/template/assets/js/main.js in a real browser."""

import re

import pytest
from playwright.sync_api import expect

from sitefiles import POSTS, TALKS, html_of, visit

LOADED = re.compile(r"\bloaded\b")
# main.js sets animationDuration to 0, but Glide still ignores input until its next tick.
SETTLE_MS = 100
VIEWER_TALKS = [path for path in TALKS if "slide-viewer-controls" in html_of(path)]

PROGRESS_DISPLAY = "getComputedStyle(document.getElementById('reading-progress')).display"
PROGRESS_WIDTH = "parseFloat(document.getElementById('reading-progress').style.width)"


# Reading progress


@pytest.mark.parametrize("path", ["/", "/writing/"])
def test_reading_progress_is_hidden_on_lists(page, path):
    visit(page, path)

    assert page.evaluate(PROGRESS_DISPLAY) == "none"


@pytest.mark.parametrize("path", [POSTS[0], *TALKS[:1], "/about/", "/reading/"])
def test_reading_progress_is_shown_on_content_pages(page, path):
    visit(page, path)

    assert page.evaluate(PROGRESS_DISPLAY) != "none"


def test_reading_progress_follows_scroll(page):
    for path in POSTS:
        visit(page, path)
        if page.evaluate("document.documentElement.scrollHeight - window.innerHeight") > 400:
            break
    else:
        pytest.skip("no post is long enough to scroll")

    assert page.evaluate(PROGRESS_WIDTH) == 0

    page.evaluate("window.scrollTo(0, (document.documentElement.scrollHeight - innerHeight) / 2)")
    page.wait_for_function(f"{PROGRESS_WIDTH} > 40 && {PROGRESS_WIDTH} < 60")

    page.evaluate("window.scrollTo(0, document.documentElement.scrollHeight)")
    page.wait_for_function(f"{PROGRESS_WIDTH} >= 99")

    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_function(f"{PROGRESS_WIDTH} === 0")


# Progressive images


def test_post_cover_is_marked_loaded(page):
    for path in POSTS:
        visit(page, path)
        if page.locator("img.post-cover-img").count():
            break
    else:
        pytest.skip("no post has a cover image")

    expect(page.locator("img.post-cover-img")).to_have_class(LOADED)


def test_book_covers_are_marked_loaded(page):
    visit(page, "/reading/")

    covers = page.locator("img.book-cover-img")
    assert covers.count() > 0
    for i in range(covers.count()):
        covers.nth(i).scroll_into_view_if_needed()
        expect(covers.nth(i)).to_have_class(LOADED)


# Slide viewer


def test_a_talk_has_a_slide_viewer():
    assert VIEWER_TALKS, "no talk renders a slide viewer"


def _open_viewer(page, path):
    visit(page, path)
    page.wait_for_function("typeof Glide !== 'undefined'")

    viewer = page.locator(".slide-viewer")
    count = int(viewer.get_attribute("data-slide-count"))
    expect(viewer.locator("[data-slide-counter]")).to_have_text(f"1 of {count}")
    return viewer, count


@pytest.mark.parametrize("path", VIEWER_TALKS)
def test_slide_viewer_navigation(page, path):
    viewer, count = _open_viewer(page, path)
    if count < 3:
        pytest.skip("needs at least three slides to test navigation")

    counter = viewer.locator("[data-slide-counter]")
    left = viewer.locator(".slide-viewer-arrow--left")
    right = viewer.locator(".slide-viewer-arrow--right")

    right.click()
    expect(counter).to_have_text(f"2 of {count}")
    page.wait_for_timeout(SETTLE_MS)

    left.click()
    expect(counter).to_have_text(f"1 of {count}")
    page.wait_for_timeout(SETTLE_MS)

    left.click()
    expect(counter).to_have_text(f"{count} of {count}")
    page.wait_for_timeout(SETTLE_MS)

    right.click()
    expect(counter).to_have_text(f"1 of {count}")
    page.wait_for_timeout(SETTLE_MS)

    page.keyboard.press("ArrowRight")
    expect(counter).to_have_text(f"2 of {count}")
    page.wait_for_timeout(SETTLE_MS)

    page.keyboard.press("ArrowLeft")
    expect(counter).to_have_text(f"1 of {count}")
    page.wait_for_timeout(SETTLE_MS)


@pytest.mark.parametrize("path", VIEWER_TALKS)
def test_slide_viewer_announces_only_after_a_change(page, path):
    viewer, count = _open_viewer(page, path)
    status = viewer.locator("[data-slide-status]")

    expect(status).to_have_text("")

    viewer.locator(".slide-viewer-arrow--right").click()
    expect(status).to_have_text(f"Slide 2 of {count}")


@pytest.mark.parametrize("path", VIEWER_TALKS)
def test_slide_viewer_ignores_arrow_keys_outside_it(page, path):
    viewer, count = _open_viewer(page, path)

    page.keyboard.press("ArrowRight")

    expect(viewer.locator("[data-slide-counter]")).to_have_text(f"1 of {count}")
    expect(viewer.locator("[data-slide-status]")).to_have_text("")
