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

.PHONY: help
help: ## Show this help
	@printf "$(BOLD)$(CYAN)Hugo Blog Development Commands$(RESET)\n\n"
	@grep -hE '^[a-zA-Z_-]+:.*## ' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "  $(GREEN)%-16s$(RESET) %s\n", $$1, $$2}'
	@printf "\n$(BOLD)Parameters:$(RESET)\n"
	@printf "  $(YELLOW)PORT=8080$(RESET)        Change server port (default: 1313)\n"
	@printf "  $(YELLOW)ENV=production$(RESET)   Change environment (default: development)\n"
	@printf "  $(YELLOW)DRAFTS=false$(RESET)     Disable drafts in serve commands\n"
	@printf "  $(YELLOW)PDF=path/to.pdf$(RESET)  PDF file to convert (for pdf-to-images)\n"
	@printf "  $(YELLOW)ARGS=\"--help\"$(RESET)    Arguments for the hugo target\n"
	@printf "  $(YELLOW)SINCE=2025-01-01$(RESET) Only fetch posts dated on or after this day\n"

.PHONY: docker-check
docker-check: ## Fail if the Docker daemon is not available
	@docker info >/dev/null 2>&1 || { printf "$(BOLD)$(RED)ERROR: Docker daemon is not available. Start Docker and retry.$(RESET)\n" >&2; exit 1; }

# Development servers
.PHONY: serve
serve: docker-check ## Start development server with drafts
	$(DOCKER_RUN) -p $(PORT):$(PORT) $(HUGO_IMAGE) serve --source blog --buildDrafts --bind 0.0.0.0 --port $(PORT) --environment $(ENV)

.PHONY: serve-future
serve-future: docker-check ## Start development server with drafts and future posts
	$(DOCKER_RUN) -p $(PORT):$(PORT) $(HUGO_IMAGE) serve --source blog --buildDrafts --buildFuture --bind 0.0.0.0 --port $(PORT) --environment $(ENV)

.PHONY: serve-prod
serve-prod: docker-check ## Start production-like server
	$(DOCKER_RUN) -p $(PORT):$(PORT) $(HUGO_IMAGE) serve --source blog --environment production --bind 0.0.0.0 --port $(PORT)

.PHONY: serve-clean
serve-clean: docker-check ## Start server without drafts
	$(DOCKER_RUN) -p $(PORT):$(PORT) $(HUGO_IMAGE) serve --source blog --environment $(ENV) --bind 0.0.0.0 --port $(PORT)

# Building
.PHONY: build
build: docker-check ## Build site for development
	$(DOCKER_RUN) $(HUGO_IMAGE) --source blog --minify --cleanDestinationDir --gc --environment $(ENV)

.PHONY: build-prod
build-prod: docker-check ## Build site for production
	$(DOCKER_RUN) $(HUGO_IMAGE) --source blog --minify --cleanDestinationDir --gc --environment production

# Utilities
.PHONY: hugo
hugo: docker-check ## Run any hugo command (usage: make hugo ARGS="--help")
	$(DOCKER_RUN) -it $(HUGO_IMAGE) --source blog $(ARGS)

.PHONY: clean
clean: ## Clean build artifacts
	rm -rf blog/public blog/resources

.PHONY: shell
shell: docker-check ## Open shell in hugo container
	$(DOCKER_RUN) -it --entrypoint /bin/sh $(HUGO_IMAGE)

.PHONY: version
version: docker-check ## Show hugo version
	$(DOCKER_RUN) $(HUGO_IMAGE) version

.PHONY: check
check: docker-check ## Validate hugo installation and config
	$(DOCKER_RUN) $(HUGO_IMAGE) config --source blog

# Python Docker image, rebuilt only when its inputs change
.PHONY: python-build
python-build: $(PYTHON_STAMP) ## Build Python Docker image with dependencies

$(PYTHON_STAMP): Dockerfile.python requirements.txt | docker-check
	docker build -f Dockerfile.python -t $(PYTHON_IMAGE) .
	@mkdir -p $(@D)
	@touch $@

# Python scripts
.PHONY: fetch
fetch: YES_ARG := --yes
fetch: fetch-medium fetch-devto ## Run every fetch command without asking (SINCE=YYYY-MM-DD limits posts)

.PHONY: fetch-medium
fetch-medium: $(PYTHON_STAMP) ## Fetch posts from Medium
	$(PYTHON_RUN) python -m scripts posts medium $(SINCE_ARG) $(YES_ARG)

.PHONY: fetch-devto
fetch-devto: $(PYTHON_STAMP) ## Fetch posts from Dev.to
	$(PYTHON_RUN) python -m scripts posts devto $(SINCE_ARG) $(YES_ARG)

.PHONY: book
book: $(PYTHON_STAMP) ## Fill a book's missing isbn and cover (FILE=blog/content/reading/x.md)
	@printf "$(GRAY)%s$(RESET)\n" '$(PYTHON_RUN) python scripts/book.py --file "$(FILE)"'
	@$(PYTHON_RUN) python scripts/book.py --file "$(FILE)"

.PHONY: book-add
book-add: $(PYTHON_STAMP) ## Add a book (TITLE=... AUTHOR=... ISBN=... ORDER=1000 CATEGORY=currently-reading|non-fiction|fiction)
	@$(subst -it ,,$(PYTHON_RUN)) python scripts/book.py --title "$$TITLE" --author "$$AUTHOR" --isbn "$$ISBN" --order "$$ORDER" --category "$$CATEGORY"

.PHONY: books
books: ## Fill the missing isbn and cover of every book
	@for file in blog/content/reading/*.md; do \
		[ "$$(basename "$$file")" = "_index.md" ] && continue; \
		$(MAKE) --no-print-directory book FILE="$$file" || echo "FAILED: $$file"; \
	done

.PHONY: pdf-to-images
pdf-to-images: $(PYTHON_STAMP) ## Convert PDF slides to images (PDF=path/to.pdf)
	@if [ -z "$(PDF)" ]; then \
		echo "Error: PDF parameter is required"; \
		echo "Usage: make pdf-to-images PDF=path/to/presentation.pdf"; \
		exit 1; \
	fi
	$(PYTHON_RUN) python -m scripts slides $(PDF)

.PHONY: test
test: $(PYTHON_STAMP) ## Run Python tests
	docker run --rm -v $(CURDIR):/app -w /app $(PYTHON_IMAGE) python -m pytest tests/

# E2E Docker image, rebuilt only when its inputs change
$(E2E_STAMP): Dockerfile.e2e requirements-e2e.txt | docker-check
	docker build -f Dockerfile.e2e -t $(E2E_IMAGE) .
	@mkdir -p $(@D)
	@touch $@

.PHONY: e2e
e2e: docker-check $(E2E_STAMP) ## Run e2e tests against a production build
	$(DOCKER_RUN) $(HUGO_IMAGE) --source blog --minify --gc --cleanDestinationDir --environment production --baseURL http://localhost:8000/ --destination /app/$(E2E_SITE)
	docker run --rm --ipc=host -v $(CURDIR):/app -w /app -e E2E_SITE=$(E2E_SITE) $(E2E_IMAGE)

.PHONY: fix
fix: docker-check ## Run all pre-commit hooks, applying every autofix
	pre-commit run --all-files
