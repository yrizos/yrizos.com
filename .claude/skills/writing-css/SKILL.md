---
name: writing-css
description: Writing or changing SCSS in blog/themes/template/assets/css. Component variables, tokens, breakpoints, font sizes and gaps.
---

# Writing CSS

Tokens live in `_config.scss` only. The nine colors and two font families are `:root` custom properties declared there once. SCSS globals point at them.

Applies to every `_*.scss` in `blog/themes/template/assets/css/` except `_config.scss` and `_fonts.scss`. `_fonts.scss` only declares `@font-face` rules.

## Component file

1. Component variables at the top, grouped: Colors, Spacing, Sizes, Typography. Add Motion only for a link color transition of at most 150ms.
2. Variable values reference `_config.scss` globals only.
3. Rule bodies use component variables only.

Naming: `$component-element-property`, such as `$series-border-color`, `$series-item-padding`, `$series-item-gap`, `$series-current-font-weight`.

Register a new partial's import in `main.scss`.

```scss
// ============================================
// WIDGET
// ============================================

// Colors
$widget-bg: $color-stone;

// Spacing
$widget-padding: $space-normal;

.widget {
  padding: $widget-padding;
  background: $widget-bg;
}
```

## Rule bodies

- Never put a global token or a literal in a rule body. Structural literals are allowed: `0`, `100%`, `1fr`, `auto`, `none` and the clip values of the visually-hidden rule.
- Never do arithmetic on a `_config.scss` global in a rule body, such as `$space-normal * 2`.
- Oxblood (`--color-link`) is for link text, the current menu item, focus or hover outlines, syntax keywords and slide-viewer control text. Never a background.

## Breakpoints

Defined once in `_config.scss`.

| Name | Starts at | Query |
|---|---|---|
| mobile | below 768px | none, the base style |
| tablet | 768px | `min-width: 48em` |
| desktop | 1200px | `min-width: 75em` |
| wide | 1600px | `min-width: 100em` |

- Write mobile first. Override upward with `@include breakpoint('tablet' | 'desktop' | 'wide')`.
- The `breakpoint` mixin (width) and the `media-feature` mixin (`motion-ok`, `hover`, `forced-colors`) in `_config.scss` are the only places that emit a media query.
- Never use `max-width` queries.
- Change a breakpoint in the `$breakpoints` map only.

## Font sizes

- `$font-size-base` is `1rem`. Every other size is `$font-size-base` times a factor in `_config.scss`.
- `_base.scss` sets the root `html` size: `$font-size-root-mobile` (93.75%, 15px), `$font-size-root` (100%, 16px) from tablet, `$font-size-root-desktop` (106.25%, 17px) from desktop, `$font-size-root-wide` (112.5%, 18px) from wide. Percentages respect the reader's browser font setting.
- Sizes: `$font-size-small` (0.875), `$font-size-base` (1), `$font-size-large` (1.25), `$font-size-heading` (1.625), `$font-size-title` (2.25), `$font-size-title-mobile` (2), `$font-size-display` (8, the 404 code). `$font-size-inline` (`1em`) is the one relative size.
- Weights: `$font-weight-normal` (400), `$font-weight-strong` (600).
- A new size is a design change. Never use a literal font size or an `em` scale.

## Gaps

- `$space-base` is `1rem`. Every margin, padding and gap is a `$space-*` token in `_config.scss`, `$space-base` times a factor.
- Add a new gap to `_config.scss` as a factor of the base. Never use a literal gap.
- `em` is allowed only where size must follow the surrounding text: the paragraph margin (`$space-paragraph`), underline offsets and inline `code` (`font-size: 1em`). Each is still a token.

## E2E tests

After changing styles, update the tests in `e2e/` that no longer match, following the `writing-e2e-tests` skill. Layout and design rules are checked in `e2e/test_layout.py`.

Done when every variable traces to a `_config.scss` global and no rule body holds a literal or a global.
