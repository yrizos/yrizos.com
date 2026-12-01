# Hugo Blog Makefile
# Provides convenient Docker-based commands for Hugo development

MAKEFLAGS += --warn-undefined-variables --no-builtin-rules
.DEFAULT_GOAL := help
.DELETE_ON_ERROR:

# Variables
HUGO_VERSION := v0.151.2
HUGO_IMAGE := ghcr.io/gohugoio/hugo:$(HUGO_VERSION)
DOCKER_RUN := docker run --rm -v $(CURDIR):/app -w /app
PYTHON_IMAGE := python-scripts:latest
PYTHON_STAMP := .cache/python-image.stamp
PYTHON_RUN := docker run --rm -it -v $(CURDIR):/app -w /app -e PYTHONUNBUFFERED=1 -e TERM=$(TERM) -e FORCE_COLOR=1 $(PYTHON_IMAGE)
E2E_IMAGE := e2e-tests:latest
E2E_STAMP := .cache/e2e-image.stamp
E2E_SITE := .cache/e2e/public

# Colors
RESET := \033[0m
BOLD := \033[1m
GREEN := \033[32m
RED := \033[31m
CYAN := \033[36m
YELLOW := \033[33m
GRAY := \033[90m

# Variables with defaults
PORT ?= 1313
ENV ?= development
DRAFTS ?= true
PDF ?=
FILE ?=
TITLE ?=
AUTHOR ?=
ISBN ?=
ORDER ?= 1000
ARGS ?=
SINCE ?=
SINCE_ARG = $(if $(SINCE),--since $(SINCE))
YES_ARG ?=
MERMAID_VERSION ?= 11.17.2
MERMAID_DIR := blog/static/vendor/mermaid/$(MERMAID_VERSION)

.PHONY: help
help: ## Show this help
	@grep -hE '^[a-zA-Z0-9_-]+:.*## ' $(MAKEFILE_LIST) | awk -F ':.*## ' 'BEGIN { if (system("test -t 1") == 0) { c = "\033[32m"; r = "\033[0m" } } {printf "  %s%-20s%s %s\n", c, $$1, r, $$2}'

.PHONY: docker-check
docker-check:
	@docker info >/dev/null 2>&1 || { printf "$(BOLD)$(RED)ERROR: Docker daemon is not available. Start Docker and retry.$(RESET)\n" >&2; exit 1; }

# Site
.PHONY: serve
serve: docker-check ## Start development server with drafts
	$(DOCKER_RUN) -p $(PORT):$(PORT) $(HUGO_IMAGE) serve --source blog --buildDrafts --bind 0.0.0.0 --port $(PORT) --environment $(ENV)

.PHONY: build
build: docker-check ## Build site for development
	$(DOCKER_RUN) $(HUGO_IMAGE) --source blog --minify --cleanDestinationDir --gc --environment $(ENV)

.PHONY: clean
clean: ## Clean build artifacts
	rm -rf blog/public blog/resources

.PHONY: hugo
hugo: docker-check ## Run any hugo command (usage: make hugo ARGS="--help")
	$(DOCKER_RUN) -it $(HUGO_IMAGE) --source blog $(ARGS)

.PHONY: hugo-shell
hugo-shell: docker-check ## Open shell in hugo container
	$(DOCKER_RUN) -it --entrypoint /bin/sh $(HUGO_IMAGE)

# Content
.PHONY: fetch
fetch: YES_ARG := --yes
fetch: fetch-medium fetch-devto fetch-talentlms ## Run every fetch command without asking (SINCE=YYYY-MM-DD limits posts)

.PHONY: fetch-medium
fetch-medium: $(PYTHON_STAMP) ## Fetch posts from Medium
	$(PYTHON_RUN) python -m scripts posts medium $(SINCE_ARG) $(YES_ARG)

.PHONY: fetch-devto
fetch-devto: $(PYTHON_STAMP) ## Fetch posts from Dev.to
	$(PYTHON_RUN) python -m scripts posts devto $(SINCE_ARG) $(YES_ARG)

.PHONY: fetch-talentlms
fetch-talentlms: $(PYTHON_STAMP) ## Fetch posts from the TalentLMS engineering blog
	$(PYTHON_RUN) python -m scripts posts talentlms $(SINCE_ARG) $(YES_ARG)

.PHONY: fetch-projects
fetch-projects: $(PYTHON_STAMP) ## Save the project mini sites' events and katas feeds to blog/data
	$(subst -it ,,$(PYTHON_RUN)) python -m scripts projects

.PHONY: book-add
book-add: $(PYTHON_STAMP) ## Add a book (TITLE=... AUTHOR=... ISBN=... ORDER=1000 CATEGORY=currently-reading|non-fiction|fiction)
	@$(subst -it ,,$(PYTHON_RUN)) python scripts/book.py --title "$$TITLE" --author "$$AUTHOR" --isbn "$$ISBN" --order "$$ORDER" --category "$$CATEGORY"

.PHONY: book-fill
book-fill: $(PYTHON_STAMP) ## Fill a book's missing isbn and cover (FILE=blog/content/reading/x.md)
	@printf "$(GRAY)%s$(RESET)\n" '$(PYTHON_RUN) python scripts/book.py --file "$(FILE)"'
	@$(PYTHON_RUN) python scripts/book.py --file "$(FILE)"

.PHONY: books-fill
books-fill: ## Fill the missing isbn and cover of every book
	@for file in blog/content/reading/*.md; do \
		[ "$$(basename "$$file")" = "_index.md" ] && continue; \
		$(MAKE) --no-print-directory book-fill FILE="$$file" || echo "FAILED: $$file"; \
	done

.PHONY: pdf-to-images
pdf-to-images: $(PYTHON_STAMP) ## Convert PDF slides to images (PDF=path/to.pdf)
	@if [ -z "$(PDF)" ]; then \
		echo "Error: PDF parameter is required"; \
		echo "Usage: make pdf-to-images PDF=path/to/presentation.pdf"; \
		exit 1; \
	fi
	$(PYTHON_RUN) python -m scripts slides $(PDF)

# Vendor
.PHONY: vendor-mermaid
vendor-mermaid: docker-check ## Vendor the Mermaid ESM build (MERMAID_VERSION=...)
	@mkdir -p $(MERMAID_DIR)
	docker run --rm -v $(CURDIR)/$(MERMAID_DIR):/out -w /tmp node:alpine sh -c 'rm -rf /out/* && npm pack mermaid@$(MERMAID_VERSION) --silent && tar -xzf mermaid-*.tgz && cp package/LICENSE package/dist/mermaid.esm.min.mjs /out/ && mkdir -p /out/chunks/mermaid.esm.min && cp package/dist/chunks/mermaid.esm.min/*.mjs /out/chunks/mermaid.esm.min/'

# Quality
.PHONY: test-scripts
test-scripts: $(PYTHON_STAMP) ## Run Python tests
	docker run --rm -v $(CURDIR):/app -w /app $(PYTHON_IMAGE) python -m pytest tests/

.PHONY: test-e2e
test-e2e: docker-check $(E2E_STAMP) ## Run e2e tests against a production build
	$(DOCKER_RUN) $(HUGO_IMAGE) --source blog --minify --gc --cleanDestinationDir --environment production --baseURL http://localhost:8000/ --destination /app/$(E2E_SITE)
	docker run --rm --ipc=host -v $(CURDIR):/app -w /app -e E2E_SITE=$(E2E_SITE) $(E2E_IMAGE)

.PHONY: fix
fix: docker-check ## Run all pre-commit hooks, applying every autofix
	pre-commit run --all-files

.PHONY: lint
lint: docker-check ## Run the check-only hooks and report problems without fixing
	@status=0; \
	for h in check-merge-conflict check-case-conflict check-added-large-files check-yaml check-toml detect-private-key gitleaks actionlint hugo-build book-goodreads-url book-image front-matter-toml front-matter-yaml front-matter-writing-fields front-matter-speaking-fields front-matter-reading-fields front-matter-reading-index scss-raw-media scss-derived-colors js-markup-strings; do \
		pre-commit run $$h --all-files || status=1; \
	done; \
	exit $$status

.PHONY: hooks-install
hooks-install: ## Install the pre-commit hooks
	pre-commit install

.PHONY: hooks-uninstall
hooks-uninstall: ## Uninstall the pre-commit hooks
	pre-commit uninstall

# Docker images
.PHONY: build-hugo-image
build-hugo-image: docker-check ## Pull the Hugo Docker image
	docker pull $(HUGO_IMAGE)

.PHONY: build-scripts-image
build-scripts-image: $(PYTHON_STAMP) ## Build the scripts Docker image

.PHONY: build-e2e-image
build-e2e-image: $(E2E_STAMP) ## Build the e2e Docker image

# Image stamps: rebuilt only when their inputs change
$(PYTHON_STAMP): Dockerfile.python requirements.txt | docker-check
	docker build -f Dockerfile.python -t $(PYTHON_IMAGE) .
	@mkdir -p $(@D)
	@touch $@

$(E2E_STAMP): Dockerfile.e2e requirements-e2e.txt | docker-check
	docker build -f Dockerfile.e2e -t $(E2E_IMAGE) .
	@mkdir -p $(@D)
	@touch $@
