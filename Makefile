.PHONY: setup lint typecheck test check
setup:
	uv sync
lint:
	uv run ruff check . && uv run ruff format --check .
typecheck:
	uv run mypy
test:
	uv run pytest -m "not integration"
check: lint typecheck test