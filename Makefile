# SPDX-FileCopyrightText: 2026 Sebastien Rousseau <sebastienrousseau@users.noreply.github.com>
# SPDX-License-Identifier: Apache-2.0 OR MIT

.PHONY: help install dev test lint format type-check security verify-versions file-length mail-addresses clean check demo man man-check install-man uninstall-man wheel-man wheel-check

PYTHON ?= python3
VENV ?= .venv
PYTEST ?= $(if $(wildcard $(VENV)/bin/pytest),$(VENV)/bin/pytest,pytest)
RUFF ?= $(if $(wildcard $(VENV)/bin/ruff),$(VENV)/bin/ruff,ruff)
BLACK ?= $(if $(wildcard $(VENV)/bin/black),$(VENV)/bin/black,black)
MYPY ?= $(if $(wildcard $(VENV)/bin/mypy),$(VENV)/bin/mypy,mypy)
VHS ?= $(shell which vhs 2>/dev/null || echo /opt/homebrew/bin/vhs)

demo: ## Generate terminal demo animation gif using vhs
	$(VHS) .github/demo.tape


help: ## Show this help message
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

install: ## Install production dependencies
	pip install -e .

dev: ## Install all dependencies (including dev)
	pip install -e ".[ilp]" pytest pytest-cov ruff black mypy bandit

test: ## Run unit tests with the 100% line+branch coverage gate
	$(PYTEST) tests/ \
		--cov=reconcile_mcp --cov-branch \
		--cov-report=term-missing --cov-fail-under=100 -v

lint: ## Run linters (ruff + black check)
	$(RUFF) check reconcile_mcp/ tests/ fuzz/
	$(BLACK) --check reconcile_mcp/ tests/ fuzz/

format: ## Auto-format code (ruff fix + black)
	$(RUFF) check --fix reconcile_mcp/ tests/ fuzz/
	$(BLACK) reconcile_mcp/ tests/ fuzz/

type-check: ## Run mypy type checking
	$(MYPY) reconcile_mcp/

security: ## Run security scan (bandit)
	bandit -r reconcile_mcp/ -c pyproject.toml 2>/dev/null || bandit -r reconcile_mcp/ -ll 2>/dev/null || true

verify-versions: ## Verify version consistency across all project manifests
	$(PYTHON) scripts/verify_versions.py

file-length: ## Fail on any tracked .py file over 500 lines
	$(PYTHON) scripts/check_file_length.py

mail-addresses: ## Fail on a mail address that is not a GitHub noreply one
	$(PYTHON) scripts/check_mail_addresses.py

# The manual page: the options come from the argument parser, the rest from
# man/reconcile-mcp.include. Nobody edits the page itself.
PROG := reconcile-mcp
VERSION := $(shell sed -n 's/^version = "\(.*\)"/\1/p' pyproject.toml)
BUILD ?= build
MAN_PYTHON ?= $(if $(wildcard $(VENV)/bin/python),$(VENV)/bin/python,$(PYTHON))
MANPAGE := $(BUILD)/man/$(PROG).1
PREFIX ?= /usr/local
MANDIR ?= $(PREFIX)/share/man/man1

man: ## Build the manual page from the argument parser
	@mkdir -p $(dir $(MANPAGE))
	COLUMNS=80 $(MAN_PYTHON) -c 'from argparse_manpage.cli import main; main()' \
		--module reconcile_mcp.server --function build_parser \
		--prog $(PROG) --project-name $(PROG) --version $(VERSION) \
		--description "MCP server that matches payments with bank statements" \
		--manual-title "$(PROG) manual" --author "Sebastien Rousseau" \
		--url https://github.com/sebastienrousseau/$(PROG) \
		--include man/$(PROG).include --output $(MANPAGE)

man-check: man ## Fail when man has anything to say about the page
	@out=$$(man --warnings -E UTF-8 -l -Tutf8 -Z $(MANPAGE) 2>&1 >/dev/null) \
		&& test -z "$$out" || { echo "$$out" >&2; exit 1; }

install-man: man ## Install the manual page under DESTDIR/PREFIX
	install -d $(DESTDIR)$(MANDIR)
	install -m 644 $(MANPAGE) $(DESTDIR)$(MANDIR)/$(PROG).1

uninstall-man: ## Remove the manual page from DESTDIR/PREFIX
	rm -f $(DESTDIR)$(MANDIR)/$(PROG).1

# poetry-core packs whatever pyproject.toml includes. In a wheel, what stands
# under <name>-<version>.data/data is unpacked below the prefix (that is the
# wheel format), so the pages arrive in share/man/man1. `poetry build` alone
# makes a wheel without them: run `make wheel-man` first.
DIST       ?= dist
WHEEL_NAME := reconcile_mcp
WHEEL_VER  := $(VERSION)
WHEEL_MAN  := $(WHEEL_NAME)-$(WHEEL_VER).data/data/share/man/man1

wheel-man: man ## Put the manual pages where the build packs them into the wheel
	rm -rf $(WHEEL_NAME)-*.data
	install -d $(WHEEL_MAN)
	install -m 644 $(MANPAGE) $(WHEEL_MAN)

wheel-check: ## Fail when the wheel in DIST lacks the page of a program
	@set -e; for program in $(PROG); do \
		$(MAN_PYTHON) -m zipfile -l $(DIST)/$(WHEEL_NAME)-$(WHEEL_VER)-*.whl \
			| grep -F "$(WHEEL_MAN)/$$program.1 " \
			|| { echo "no manual page in the wheel: $$program"; exit 1; }; \
	done

clean: ## Remove build artifacts and caches
	rm -rf build/ dist/ reconcile_mcp-*.data/ *.egg-info .eggs/
	rm -rf .pytest_cache/ .mypy_cache/ .ruff_cache/ htmlcov/
	rm -rf coverage.xml .coverage
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name '*.pyc' -delete 2>/dev/null || true

check: lint type-check test verify-versions file-length mail-addresses man-check ## Run all verification gates
