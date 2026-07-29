.PHONY: dev down lint test build migrate seed

dev:
	docker compose up --build

down:
	docker compose down

lint:
	cd backend && uv run ruff check . && uv run mypy app
	cd frontend && npm run lint

test:
	cd backend && uv run pytest
	cd frontend && npm run test

build:
	docker compose build

migrate:
	docker compose run --rm api alembic upgrade head

seed:
	docker compose exec api python -m app.seed
