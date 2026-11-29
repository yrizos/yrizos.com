---
name: writing-e2e-tests
description: Writing or changing the Playwright end-to-end tests in e2e/. Also after any change to templates, SCSS or main.js that makes an existing test out of date.
---

# Writing E2E tests

Playwright for Python with pytest. The suite runs against a production Hugo build served at `http://localhost:8000`, the build's `baseURL`.

## Files

- `conftest.py`: serves the built site and defines the `page` fixture.
- `sitefiles.py`: shared helpers `PATHS`, `POSTS`, `TALKS`, `SITE`, `visit(page, path)` and `html_of(path)`.
- `test_pages.py`: content pages. `test_layout.py`: layout and design rules. `test_js.py`: `main.js` behavior. `test_crawl.py`: every sitemap page.

## Rules

- Take the `page` fixture. It is offline and fails the test on any local console error, uncaught exception, HTTP status of 400 or more, or failed request.
- Open pages with `visit(page, path)`, which asserts a 200 response.
- Derive lists of posts and talks from `sitefiles` so new content is covered. Never hardcode their paths.
- Parametrize one check over many paths.
- Read built HTML and CSS without a browser through `html_of(path)` and `SITE`. Use the browser only for behavior and layout.
- Use `expect` from `playwright.sync_api` for assertions that must wait.
- The suite reads the build in `.cache/e2e/public`. `make test-e2e` rebuilds it, so changes to content or theme show only after that run.
