# Makefile — Poetry-based, CLI-first (pass flags via ARGS)
# Examples:
#   make init-env
#   make dry-run ARGS="--csv masha-marathon3.csv --calendar primary"
#   make sync-clean ARGS="--csv masha-marathon3.csv --calendar primary"

PY ?= poetry run python

.PHONY: help init-env install auth dry-run sync cleanup sync-clean freeze shell clean

help:
	@echo "make init-env    # bootstrap Poetry env + pyproject + deps"
	@echo "make install     # install deps (poetry)"
	@echo "make auth        # OAuth flow (opens browser) + your ARGS"
	@echo "make dry-run     # no writes; forwards ARGS to sync_calendar.py"
	@echo "make sync        # upsert only; forwards ARGS"
	@echo "make cleanup     # delete orphans; forwards ARGS"
	@echo "make sync-clean  # upsert + delete; forwards ARGS"
	@echo "make freeze      # export requirements.txt"
	@echo "make shell       # poetry shell"
	@echo "make clean       # remove poetry venv (careful)"
	@echo ""
	@echo 'Pass flags via ARGS, e.g.: make sync-clean ARGS="--csv data.csv --calendar primary"'

# One-shot bootstrap:
# - ensures Poetry venv lives inside the project
# - creates pyproject.toml if missing
# - adds required deps
# - installs everything
init-env:
	poetry config virtualenvs.in-project true
	@if [ ! -f pyproject.toml ]; then \
	  poetry init --name calendar-sync --description "CSV → Google Calendar sync" \
	    --author "you <you@example.com>" --license "MIT" \
	    --dependency google-api-python-client \
	    --dependency google-auth-httplib2 \
	    --dependency google-auth-oauthlib \
	    --dependency python-dateutil \
	    --no-interaction; \
	else \
	  echo "pyproject.toml exists — skipping poetry init"; \
	fi
	poetry install

install:
	poetry install

# Runs the script but adds --dry-run to force the OAuth flow safely
auth: install
	$(PY) sync_calendar.py $(ARGS) --dry-run

dry-run: install
	$(PY) sync_calendar.py $(ARGS) --dry-run

sync: install
	$(PY) sync_calendar.py $(ARGS)

cleanup: install
	$(PY) sync_calendar.py $(ARGS) --cleanup

sync-clean: install
	$(PY) sync_calendar.py $(ARGS) --cleanup

# Useful for CI images or Airflow that want requirements.txt
freeze: install
	poetry export -f requirements.txt --without-hashes -o requirements.txt

shell:
	poetry shell

# NUKES poetry venv(s) for this project (you'll re-create on next install)
clean:
	poetry env remove --all || true
