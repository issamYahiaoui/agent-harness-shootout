.PHONY: dev test lint typecheck format run serve docker stats bench numbers numbers-check commits web-check demo

dev:
	uv sync
	cd web && pnpm install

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

serve:
	uv run shootout serve --migrate

docker:
	docker build -t agent-harness-shootout .

# "By the numbers" (STANDARDS 4.13): measure, then write the README table from the results.
stats:
	uv run python scripts/by_the_numbers.py stats $(if $(IMAGE_SIZE_BYTES),--image-size-bytes $(IMAGE_SIZE_BYTES))
	uv run python scripts/by_the_numbers.py render

bench:
	uv run python scripts/by_the_numbers.py bench
	uv run python scripts/by_the_numbers.py render

numbers: stats bench

numbers-check:
	uv run python scripts/by_the_numbers.py check

commits:
	uv run python scripts/check_commits.py $(or $(RANGE),origin/main..HEAD)

web-check:
	cd web && pnpm lint && pnpm format:check && pnpm typecheck && pnpm test

# README demo and walkthrough video, from the Playwright scripts in web/demo/ (STANDARDS 4.15).
demo:
	bash scripts/demo.sh
