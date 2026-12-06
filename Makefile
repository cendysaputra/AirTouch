# Shortcuts for common tasks. On Windows without make, run the commands directly.
PYTHON ?= python

.PHONY: install dev run dry-run test lint format typecheck check clean

install:
	$(PYTHON) -m pip install -r requirements.txt

dev:
	$(PYTHON) -m pip install -r requirements-dev.txt
	$(PYTHON) -m pip install -e .

run:
	$(PYTHON) -m airtouch

dry-run:
	$(PYTHON) -m airtouch --dry-run

test:
	$(PYTHON) -m pytest

lint:
	ruff check airtouch tests
	ruff format --check airtouch tests

format:
	ruff check --fix airtouch tests
	ruff format airtouch tests

typecheck:
	mypy

check: lint typecheck test

clean:
	rm -rf build dist *.egg-info .pytest_cache .mypy_cache .ruff_cache
	find . -name __pycache__ -type d -prune -exec rm -rf {} +
