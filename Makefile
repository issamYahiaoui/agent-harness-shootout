.PHONY: dev test lint typecheck format run docker

dev:
	uv sync

test:
	uv run pytest --cov=shootout --cov-report=term-missing

lint:
	uv run ruff check .
	uv run ruff format --check .

typecheck:
	uv run pyright

format:
	uv run ruff format .
	uv run ruff check --fix .

run:
	uv run shootout run

docker:
	docker build -t agent-harness-shootout .
