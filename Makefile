UV ?= uv

.PHONY: setup test lint eval

setup:
	$(UV) sync --locked --extra test

test:
	$(UV) run --locked --extra test python -m pytest

lint:
	$(UV) run --locked --extra test python -m ruff check .

eval:
	$(UV) run --locked --extra test python scripts/run_evals.py
