# AGENTS.md

This repository is a Hugo blog, built and served through Docker via the Makefile.
Before changing code, read `README.md` for commands, repository layout, and content-import instructions.

## Scope and precedence

When instructions conflict, use this order:
1. System/developer/user instructions.
2. This file.
3. Existing repository conventions and nearby code.
4. Generic best practices.

## Boundaries

Never:
- Never run `git reset --hard`.
- Never bypass commit signing (`--no-gpg-sign` or equivalent).
- Never add AI attribution to a commit message or PR description ("Generated with Claude Code," "Co-Authored-By: Claude," or similar).
- Never commit unless the user explicitly asked for a commit in the current turn.
- Never edit generated output directly: `blog/public/`, `blog/resources/`, `.ruff_cache/`.
- Never mix TOML and YAML front matter within one content section.
- Never invent front matter fields.
- Never automate, bypass, or auto-answer the yes/no/exit confirmation prompt in `make fetch-medium` or `make fetch-devto` — it is the only guard against duplicate or unwanted content.
- Never redeclare the HTML skeleton in a page template — `baseof.html` owns `header`/`main`/`aside`; page templates fill blocks only. `404.html` fills the `chrome` block to leave out the header and aside.
- Never rewrite runtime markup strings in `main.js` for state changes — toggle classes or swap icon names instead.
- Never put a global SCSS token or a literal value directly in a component rule body — use component variables (see SCSS component system). Structural literals are allowed: `0`, `100%`, `1fr`, `auto`, `none` and the clip values of the visually-hidden rule.
- Never do arithmetic on a `_config.scss` global inside a component rule body (e.g. `$space-normal * 2`).
- Never load fonts from Google Fonts or any other third-party host. Fonts are local files in `blog/themes/template/static/fonts/`.
- Never use a font family other than Source Sans 3 (all text) and Source Code Pro (`code`, `pre`, `kbd`, `samp`).
- Never use dark mode, border radius, box shadows, gradients, horizontal rules, arrow glyphs or any color outside the nine color tokens. The exceptions are the circular 404 avatar (`border-radius: 50%` on `.not-found__avatar`), the one rule drawn by `.post-footer::before`, and the system colors inside `forced-colors` queries.
- Never use oxblood (`--color-link`) as a background. It is only for link text, the current menu item, focus or hover outlines, syntax keywords and slide-viewer control text.

Always:
- Always check both `blog/layouts/` and `blog/themes/template/layouts/` before assuming a layout is single-sourced. `blog/layouts/` overrides the theme copy for site-specific behavior; edit the theme copy for the general case.
- Always keep commits signed (already configured — plain `git commit` signs automatically).
- Always use `git restore <file>` to discard a file's working-tree changes, or `git restore --staged <file>` to unstage, instead of `git reset --hard`. If a hard reset is explicitly requested, warn about permanent data loss and offer these two instead.

## Decision / stop rules

Proceed when the requested outcome and affected scope are clear from the request and repository context.

Ask before editing only when a blocking ambiguity would require guessing:
- multiple materially different interpretations of the requested behavior;
- unclear target/scope that repository inspection cannot resolve;
- conflicting requirements that instruction precedence cannot reconcile;
- a destructive or externally consequential action not explicitly authorized.

Do not ask merely because an implementation detail was left unspecified if existing code, tests, or repository conventions already determine it. A question gets an answer, not an implementation — information requests do not imply a request for code changes.

Scope discipline:
- Make the smallest change that satisfies the request.
- Do not add unrelated features, refactors, dependency updates, or speculative cleanup.
- Preserve existing behavior outside the requested change.

Literal interpretation:
- "Create a file" = create only that file, only the specified content.
- "Add a function" = add only that function.
- "Fix a bug" = fix only that bug.

## Verification

For every change:
1. Inspect the working tree before editing when useful.
2. Make the smallest change.
3. Run the most relevant tests/checks.
4. Before declaring the work complete, run `pre-commit run --all-files` (`.pre-commit-config.yaml` has the full hook list).
5. If committing, run this sequence immediately before the commit:
   1. `git status --short`
   2. `git diff`
   3. Read every modified file from disk, not from memory of the edit.
   4. Verify only intended changes remain — nothing changed by accident, nothing incomplete, nothing unrelated pulled in.
   5. Commit with a signed `git commit`.

The filesystem is the source of truth, not the chat history.

### Python scripts and tests

- Run `make test-scripts` after any change touching `scripts/` and before declaring that work complete, to confirm nothing broke.
- Every new function or behavior change in `scripts/` needs a corresponding new or updated test in `tests/`.
- Tests must never make real network/API calls (Medium, Dev.to, or any HTTP request) — mock them (e.g. `monkeypatch`, fakes/stubs), so the suite is deterministic and offline.

### Commit messages

Format:
```
type: imperative subject under 50 chars

- Describe the functional change.
- Add another bullet when needed.
```

Allowed types: `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `chore`, `ci`, `build` (whichever matches the primary change).

Rules:
- lowercase after the colon
- imperative mood (add/fix/change)
- no trailing period
- body always present, describes the functional change, NOT which files changed

Example — "Implement JWT token generation" is correct; "Add auth.js file" is wrong. "Add password validation" is correct; "Update user controller" is wrong.

Full example:
```bash
git status --short
git diff
# read every modified file
git commit -m "feat: add jwt authentication system

- Implement JWT token generation
- Add login and registration endpoints
- Add token refresh mechanism"
```

## Hugo / template conventions

- `baseof.html` owns the HTML skeleton with semantic landmarks (header, main, aside); child templates fill blocks only.
- Wrap page content in the shared container utility.
- Put reusable view logic in focused `_partials/`; document non-obvious inputs.
- Pass partial inputs explicitly, e.g. `dict "key" value` — never through globals.
- Use semantic markup: appropriate navigation elements; alt text on every image; machine-readable dates via `<time datetime="...">`; external links use `target="_blank" rel="noopener noreferrer"`.
- Design tokens for color, spacing, typography, and layout live in `_config.scss` only. The nine colors and the two font families are `:root` custom properties declared there once, and the SCSS globals point at them.
- Use Hugo Pipes for CSS/JS: unminified in development, minified/fingerprinted/cached in production.
- Reuse existing layout helpers and tokens; do not introduce ad hoc measurements.
- Render collections through shared list partials, pre-sorted before rendering, emitting human- and machine-readable metadata together.
- Interactive behavior belongs in `blog/themes/template/assets/js/main.js`. Guard every DOM lookup for a possibly-absent node.
- Use `{{-` / `-}}` to trim generated HTML whitespace.

Generic code-quality guidance (kept per instruction not to remove information, flagged as a cut candidate — research on agent context files finds this category doesn't measurably improve agent behavior since it's already implicit in model training, and it costs tokens on every read):
- Match existing code style and patterns in the file being edited.
- Add a comment only when intent is not obvious from the code itself.
- Validate inputs and handle edge cases; error messages must say what actually went wrong.
- Reuse existing utilities before writing new ones. Keep functions small and single-purpose. Avoid premature optimization.
- Test a change before calling it done.

## SCSS component system

Applies to `blog/themes/template/assets/css/_*.scss`, except `_config.scss` and `_fonts.scss`. `_fonts.scss` only declares `@font-face` rules and has no component variables.

Every component file must follow this order:
1. Component variables at the top, grouped: Colors, Spacing, Sizes, Typography (add Motion only for a link color transition of at most 150ms).
2. Variable values reference `_config.scss` globals only. Derived colors (`lighten()`/`darken()`) are not allowed.
3. Rule bodies use component variables only (see Boundaries).

Media queries use the `breakpoint` and `media-feature` mixins (see "Breakpoints, font sizes and gaps").

Naming: `$component-element-property` — e.g. `$series-border-color`, `$series-item-padding`, `$series-item-gap`, `$series-current-font-weight`.

New component pattern:
```scss
// ============================================
// COMPONENT NAME
// ============================================

// Colors
$widget-bg: $color-stone;
$widget-text: $color-ink;

// Spacing
$widget-padding: $space-normal;

// Sizes
$widget-icon-size: $space-large;

// Typography
$widget-font-weight: $font-weight-strong;

.widget {
  padding: $widget-padding;
  background: $widget-bg;
  color: $widget-text;
  font-weight: $widget-font-weight;
}
```

When adding a partial, register its import in `main.scss` or it never renders.

Before finishing an SCSS change, verify: component variables are declared at the top; every one traces to a `_config.scss` global; rule bodies contain no raw literals or direct global references; naming follows `$component-element-property`.

### Breakpoints, font sizes and gaps

Breakpoints, the base font size and the base gap are defined once in `_config.scss`. Everything else is derived from them.

| Name | Starts at | Query |
|---|---|---|
| mobile | default (below 768px) | none, it is the base style |
| tablet | 768px | `min-width: 48em` |
| desktop | 1200px | `min-width: 75em` |
| wide | 1600px | `min-width: 100em` |

Breakpoint rules:
- Write styles mobile first. The base rule is the mobile style.
- Override upward with `@include breakpoint('tablet' | 'desktop' | 'wide')`.
- Never write a raw `@media` query. The `breakpoint` mixin (width) and the `media-feature` mixin (`motion-ok`, `hover`, `forced-colors`) in `_config.scss` are the only places that emit a media query.
- Never use `max-width` queries.
- To change a breakpoint, change it in the `$breakpoints` map in `_config.scss` only.

Font size rules:
- `$font-size-base` is the one base font size. It is `1rem`.
- `_base.scss` sets the root `html` size: `$font-size-root-mobile` (93.75%, 15px) on mobile, `$font-size-root` (100%, 16px) from tablet, `$font-size-root-desktop` (106.25%, 17px) from desktop and `$font-size-root-wide` (112.5%, 18px) from wide. Percentages respect the reader's browser font setting.
- Only these sizes exist, each `$font-size-base` times a factor in `_config.scss`: `$font-size-small` (0.875), `$font-size-base` (1), `$font-size-large` (1.25), `$font-size-heading` (1.625), `$font-size-title` (2.25), `$font-size-title-mobile` (2) and `$font-size-display` (8, the 404 code). `$font-size-inline` (`1em`) is the one relative size.
- Only two weights exist: `$font-weight-normal` (400) and `$font-weight-strong` (600).
- A new size is a design change. Never use a literal font size.
- Font sizes are `rem` tokens. Do not use `em` scales for font sizes.

Gap rules:
- `$space-base` is the one base gap. It is `1rem`.
- Every margin, padding and gap is a `$space-*` token, defined in `_config.scss` as `$space-base` times a factor.
- A new gap is added to `_config.scss` as a factor of the base. Never use a literal gap.

Exception: `em` is allowed only for sizes that must follow the surrounding text, such as the paragraph margin (`$space-paragraph`), underline offsets and inline `code` (`font-size: 1em`). Each one is still a token in `_config.scss`.

## Front matter

Use exactly the format and fields defined for each section. Do not mix TOML and YAML within a section. Do not invent fields (see Boundaries).

- `blog/content/writing/*.md`
  - TOML
  - required: `title`, `date`, `draft`, `type="posts"`, `canonical_url`, `image`, `imageAlt`, `tags[]`
  - optional: `series_title`, `series_order`
- `blog/content/speaking/*.md`
  - YAML
  - required: `title`, `subtitle`, `date`, `draft`, `type="talk"`, `event`, `event_url`, `venue`, `slides_pdf`, `slides_dir`, `slide_count`, `image`, `tags`
  - optional: `co_presenter`, `description`
  - `slides_pdf` must already exist under `blog/static/slides/`
- `blog/content/reading/*.md` (book files, not `_index.md`)
  - TOML
  - required: `title`, `author`, `draft`, `goodreads_url`, `goodreads_book_id`, `isbn`, `image`, `category`, `order`
  - optional: `description`
- `blog/content/reading/_index.md`
  - only `title`

## Fast execution checklist

Before editing:
- Read `README.md` when repository context is needed.
- Identify the smallest affected surface.
- Check local patterns and relevant overrides.

After editing:
- Inspect the actual files on disk.
- Run targeted validation/tests.
- Run `pre-commit run --all-files`.
- Do not commit unless explicitly instructed.
