.PHONY: up down logs seed migrate test backend frontend fmt

up:            ## Build & run the full stack
	docker compose up --build

down:          ## Stop and remove containers
	docker compose down

logs:
	docker compose logs -f api worker

migrate:       ## Run Alembic migrations inside the api container
	docker compose exec api alembic upgrade head

seed:          ## Seed demo data
	docker compose exec api python -m app.seed

test:          ## Run backend tests (needs local Postgres for integration)
	cd backend && pytest -q

backend:       ## Run API locally with reload
	cd backend && uvicorn app.main:app --reload

frontend:      ## Run the Next.js dev server
	cd frontend && npm run dev

fmt:
	cd backend && ruff check --fix app
