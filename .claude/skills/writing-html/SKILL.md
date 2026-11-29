---
name: writing-html
description: Writing or changing Hugo templates, partials or layouts in blog/layouts and blog/themes/template/layouts.
---

# Writing HTML

## Layout sources

- Check both `blog/layouts/` and `blog/themes/template/layouts/` before assuming a layout has one source.
- `blog/layouts/` overrides the theme copy for site-specific behavior. Edit the theme copy for the general case.

## Skeleton

- `baseof.html` owns the HTML skeleton and the landmarks `header`, `main`, `aside`. Page templates fill blocks only and never redeclare the skeleton.
- `404.html` fills the `chrome` block to leave out the header and aside.
- Wrap page content in the shared container utility.

## Partials

- Put reusable view logic in a focused `_partials/` file. Document non-obvious inputs.
- Pass inputs with `dict "key" value`. Never pass them through globals.
- Render collections through the shared list partials, pre-sorted, emitting human and machine readable metadata together.
- Reuse existing layout helpers and tokens. No ad hoc measurements.

## Markup

- Use the appropriate navigation elements.
- Give every image alt text.
- Write dates as `<time datetime="...">`.
- Write external links with `target="_blank" rel="noopener noreferrer"`.
- Trim generated whitespace with `{{-` and `-}}`.

## E2E tests

After changing rendered output, update the tests in `e2e/` that no longer match, following the `writing-e2e-tests` skill. Page content and labels are checked in `e2e/test_pages.py`. Layout and design rules are checked in `e2e/test_layout.py`.

## Assets

Use Hugo Pipes for CSS and JS: unminified in development, minified, fingerprinted and cached in production.
