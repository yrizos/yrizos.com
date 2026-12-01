# AGENTS.md

Hugo blog. Read `README.md` for repository layout and content-import steps before changing code.

## Containerized

This project is fully containerized. Nothing ever runs natively.

- Host commands: `git`, `make`, `docker`, `pre-commit`. Nothing else.
- Never run `python`, `pip`, `pytest`, `ruff`, `hugo`, `node`, `npm` or `playwright` on the host.
- Every action goes through a `make` target, which runs it in Docker.
- No target for the action: ask. Never fall back to a native command.

## Make routes

Run a target only when the user asked for it or Verification requires it.

| Action | Command |
|---|---|
| List targets | `make help` |
| Dev server with drafts | `make serve` |
| Dev build | `make build` |
| Clean build output | `make clean` |
| Any Hugo command | `make hugo ARGS="..."` |
| Shell in the Hugo container | `make hugo-shell` |
| Python tests | `make test-scripts` |
| E2E tests on a production build | `make test-e2e` |
| Pre-commit hooks with autofix | `make fix` |
| Check-only hooks without autofix | `make lint` |
| Add a book | `add-book` skill |
| Fill one book's ISBN and cover | `make book-fill FILE=blog/content/reading/x.md` |
| Fill every book | `make books-fill` |
| Import posts | `make fetch-medium`, `make fetch-devto`, `make fetch-talentlms` |
| PDF slides to images | `make pdf-to-images PDF=path/to.pdf` |
| Vendor the Mermaid ESM build | `make vendor-mermaid` |
| Pull or rebuild an image | `make build-hugo-image`, `make build-scripts-image`, `make build-e2e-image` |

## Boundaries

- Never edit generated output: `blog/public/`, `blog/resources/`, `.ruff_cache/`.
- Never automate, bypass or auto-answer the confirmation prompt in `make fetch-medium` or `make fetch-devto`. It is the only guard against duplicate or unwanted content. The user runs both. `make fetch` skips the prompt, so never use it.
- Never run `git reset --hard`. When the user explicitly asks for a hard reset, warn about permanent data loss.
- These Git commands destroy work, so run one only after the user names the exact target: `git restore <path>`, `git checkout -- <path>`, `git clean`, force pushing, deleting a branch the agent does not own, and resetting or rewriting pushed commits. Unstaging with `git restore --staged <path>` keeps the changes and needs no confirmation.
- Never bypass commit signing (`--no-gpg-sign` or equivalent).
- Never add AI attribution to a commit message or PR description ("Generated with Claude Code", "Co-Authored-By: Claude" or similar).
- Never rename a heading the user wrote.
- Never replace the user's phrasing or approach unless asked.
- Never treat questions or frustration as requests to act.
- Never invent citations, quotes or statistics.

## main.js

- Interactive behavior lives in `blog/themes/template/assets/js/main.js`.
- Guard every DOM lookup for a possibly absent node.
- Change state by toggling classes or swapping icon names.

## Front matter

One format per section, only the fields listed.

- `blog/content/writing/*.md`: TOML. Required: `title`, `date`, `draft`, `type="posts"`, `canonical_url`, `image`, `imageAlt`, `tags[]`. Optional: `series_title`, `series_order`, `description`, `meta_description`.
- `blog/content/speaking/*.md`: YAML. Required: `title`, `subtitle`, `date`, `draft`, `type="talk"`, `event`, `event_url`, `venue`, `slides_pdf`, `slides_dir`, `slide_count`, `image`, `tags`. Optional: `co_presenter`, `description`, `meta_description`. `slides_pdf` must already exist under `blog/static/slides/`.
- `blog/content/reading/*.md` (not `_index.md`): TOML. Required: `title`, `author`, `draft`, `goodreads_url`, `goodreads_book_id`, `isbn`, `image`, `category`, `order`. Optional: `description`.
- `blog/content/reading/_index.md`: `title` only.

## Scope

- Answer a question with an answer. An information request is never a request for a code change.
- Proceed when the outcome and scope are clear from the request and the repo.
- Ask before editing only when guessing would be required: several materially different readings, a target the repo cannot resolve, requirements that conflict, or a destructive or externally consequential action nobody authorized.
- Never ask about a detail that existing code, tests or conventions already determine.
- Make the smallest change that satisfies the request. Add no unrelated features, refactors, dependency updates or speculative cleanup.
- Preserve existing behavior outside the change.
- Read requests literally. "Create a file" creates only that file with only the given content. "Fix a bug" fixes only that bug.

## Verification

- Inspect the working tree before editing.
- Run the most relevant check for the change through its `make` target.
- Any change to site output (templates, SCSS, `main.js`, content labels) updates the tests in `e2e/` that no longer match, in the same change.
- Run `make fix` before declaring work complete.
- Read changed files back from disk. The filesystem is the source of truth, not the chat history.

## Skills and agents

- `writing-css`: any SCSS change.
- `writing-html`: any template, partial or layout change.
- `writing-python`: any change in `scripts/` or `tests/`.
- `writing-e2e-tests`: any change in `e2e/`.
- `commit`: before any commit. Commit only when the user asked for it this turn.
- `add-book`: adding a book.
- `site-reviewer` agent: theme, accessibility and SEO review. Run it only when the user asks.

## Pre-commit hooks

Applies to the hooks in `.pre-commit-config.yaml` and the `make fix` and `make lint` targets.

- A hook that can fix a problem fixes it, and still stops the commit when errors remain that it cannot fix.
- Every fixing hook belongs in `make fix`, and every check-only hook that runs at the pre-commit stage belongs in `make lint`, so both can also run manually.

## Enforced elsewhere

- Book files need `goodreads_url` and `image`: the `book-goodreads-url` and `book-image` hooks in `.pre-commit-config.yaml`.
- Front matter format and unlisted fields, raw `@media` and `lighten()` or `darken()` in component SCSS, markup string writes in `main.js`, and commit subject length and trailing period: the `front-matter-*`, `scss-*`, `js-markup-strings` and `commit-subject-*` hooks in `.pre-commit-config.yaml`.
- Design bans fail `make test-e2e` in `e2e/test_layout.py` and `e2e/test_crawl.py`: third-party hosts, fonts beyond Source Sans 3 and Source Code Pro, colors beyond the nine tokens, dark mode, border radius, shadows, gradients, horizontal rules and arrow glyphs. Exceptions: the circular 404 avatar (`border-radius: 50%` on `.not-found__avatar`), the one rule drawn by `.post-footer::before`, and system colors inside `forced-colors` queries. Fonts are local files in `blog/themes/template/static/fonts/`.
