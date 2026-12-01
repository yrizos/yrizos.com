# yrizos.com

Hugo-powered personal blog, built and served entirely through Docker so no local Hugo or Python install is required.

## Directory Structure

```text
.
├── .github/
│   └── workflows/
│       └── deploy-blog.yml    # GitHub Pages deployment workflow
├── blog/                      # Hugo site source containing content, layouts, and assets
│   ├── archetypes/            # Default front matter templates for new posts
│   ├── config/                # Environment-specific Hugo configuration files
│   ├── content/               # Markdown content files rendered into pages
│   ├── assets/                 # Site-level images processed by Hugo
│   ├── layouts/                # Site-specific overrides of the theme (404, feed, robots, humans, canonical notice)
│   ├── public/                 # Generated static output after building
│   ├── resources/              # Hugo cache and processed pipeline artifacts
│   ├── static/                 # Static assets (images, slides) served as-is
│   └── themes/
│       └── template/           # The site theme
│           ├── assets/         # SCSS (css/), JavaScript (js/) and vendored libraries (vendor/)
│           ├── layouts/        # Page templates, _partials/ and _markup/ render hooks
│           └── static/         # Fonts (fonts/)
├── e2e/                        # Playwright end-to-end tests run against a production build
├── scripts/                    # Utility scripts that support the blog workflow
│   ├── __main__.py             # CLI entry point
│   ├── book.py                 # Adds books and fills in their ISBN and cover
│   ├── common.py               # Shared helpers
│   ├── slides.py               # PDF slide conversion to images
│   └── posts/                  # Post importing package
│       ├── devto.py            # Dev.to-specific fetching logic
│       ├── feed.py             # Feed parsing
│       ├── importer.py         # Converts fetched posts into Hugo Markdown
│       ├── medium.py           # Medium-specific fetching logic
│       └── model.py            # Post data model
├── tests/                      # Pytest suite for the Python scripts
├── Dockerfile.e2e              # Docker image for the end-to-end tests
├── Dockerfile.python           # Docker image for Python scripts with dependencies
├── Makefile                    # Docker-based development commands
├── pyproject.toml              # Python tooling configuration
└── CNAME                       # Domain configuration used when deploying the site
```

## Local Development

The project includes a Makefile with Docker-based commands that don't require local Hugo installation.

Run `make help` at any time for the full command list.

### Requirements

| Tool | Version | Used for |
| --- | --- | --- |
| [Docker](https://www.docker.com/) | Any, with the daemon running | Running Hugo, the Python scripts and the end-to-end tests |
| [Make](https://www.gnu.org/software/make/) | Any | Running the project commands |
| [pre-commit](https://pre-commit.com/) | 3.2.0 or later | Git hooks, `make fix` and `make lint` |

### Getting Started

Clone the repository, install the Git hooks and start the development server:

```bash
git clone git@github.com:yrizos/yrizos.com.git
cd yrizos.com
make hooks-install
make serve
```

### Development Server

Start the development server with drafts enabled:

```bash
make serve
```

Visit `http://localhost:1313/` to browse the site with live reload.

Other serve options:

- `PORT=8080 make serve` - Use custom port

### Building

Build the site for development:

```bash
make build
```

Build for production:

```bash
make build ENV=production
```

Static site output goes to `blog/public/`.

### Commands

| Command | What it does |
| --- | --- |
| `make help` | Lists the available commands |
| `make serve` | Starts the development server with drafts |
| `make build` | Builds the site for development |
| `make clean` | Removes build artifacts |
| `make hugo ARGS="--help"` | Runs any Hugo command |
| `make hugo-shell` | Opens a shell in the Hugo container |
| `make fetch` | Runs every fetch command without asking, and `SINCE=YYYY-MM-DD` limits the posts |
| `make fetch-medium` | Fetches posts from Medium |
| `make fetch-devto` | Fetches posts from Dev.to |
| `make fetch-talentlms` | Fetches posts from the TalentLMS engineering blog |
| `make fetch-projects` | Saves the project mini sites' events and katas feeds to `blog/data` |
| `make book-add TITLE=... AUTHOR=... ISBN=... ORDER=1000 CATEGORY=...` | Adds a book, where `CATEGORY` is `currently-reading`, `non-fiction` or `fiction` |
| `make book-fill FILE=blog/content/reading/x.md` | Fills a book's missing ISBN and cover |
| `make books-fill` | Fills the missing ISBN and cover of every book |
| `make pdf-to-images PDF=path/to.pdf` | Converts PDF slides to images |
| `make test-scripts` | Runs the Python tests |
| `make test-e2e` | Runs the end-to-end tests against a production build |
| `make fix` | Runs all pre-commit hooks and applies every autofix |
| `make lint` | Runs the check-only hooks and reports problems without fixing |
| `make hooks-install` | Installs the pre-commit hooks |
| `make hooks-uninstall` | Uninstalls the pre-commit hooks |
| `make build-hugo-image` | Pulls the Hugo Docker image |
| `make build-scripts-image` | Builds the scripts Docker image |
| `make build-e2e-image` | Builds the end-to-end Docker image |

### Pre-commit Hooks

Install [pre-commit](https://pre-commit.com/) and enable the repository hooks:

```bash
brew install pre-commit
make hooks-install
```

This installs checks for staged files, Conventional Commit messages, and the end-to-end tests before a push.

The file checks include whitespace, line endings, conflict markers and case conflicts, YAML and TOML validation, large-file checks, private key detection, Gitleaks secret scanning, Ruff for Python scripts, and actionlint for GitHub Actions workflows. A Hugo build runs when files under `blog/` change, and book files must have `goodreads_url` and `image`.

`pre-commit run --all-files` only covers the commit stage. The end-to-end tests run on push, or on demand with `make test-e2e`.

Run the checks on staged files manually:

```bash
pre-commit run
```

Run file hooks across all tracked files:

```bash
pre-commit run --all-files
```

## Content Import Scripts

All Python scripts run in Docker containers with dependencies pre-installed. The Docker image is built automatically on first use.

### Medium Posts

Fetches posts from Medium and converts them into Hugo-ready Markdown files.

```bash
make fetch-medium
```

Fetches from: https://medium.com/feed/@yrizos

### Dev.to Posts

Fetches posts from Dev.to and converts them into Hugo-ready Markdown files.

```bash
make fetch-devto
```

Fetches from: https://dev.to/feed/yrizos

### TalentLMS Posts

Fetches posts from the TalentLMS engineering blog and converts them into Hugo-ready Markdown files. Posts that already exist in `blog/content/writing/` are skipped.

```bash
make fetch-talentlms
```

Fetches from: https://blog.talentlms.io/authors/yrizos/feed.xml

### PDF to Images

Converts PDF presentation slides to JPG images for use in talk pages.

```bash
make pdf-to-images PDF=path/to/presentation.pdf
```

## Testing

Run the Python test suite (also in Docker, dependencies included):

```bash
make test-scripts
```

## Deployment

Pushes to `main` that touch `blog/**` trigger the [`deploy-blog.yml`](.github/workflows/deploy-blog.yml) GitHub Actions workflow, which builds the Hugo site and publishes it to GitHub Pages.
