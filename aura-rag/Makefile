.PHONY: help install dev test lint docker-up docker-down

help:
	@echo "AURA RAG - Commands:"
	@echo "  make install     Install all backend and frontend dependencies"
	@echo "  make dev         Run backend and frontend in development mode"
	@echo "  make test        Run backend test suite"
	@echo "  make lint        Run ruff and mypy linters"
	@echo "  make docker-up   Start full stack via Docker Compose"
	@echo "  make docker-down Stop Docker Compose stack"

install:
	cd backend && pip install -r requirements.txt
	cd frontend && pnpm install

dev-backend:
	cd backend && uvicorn main:app --reload --port 8000

dev-frontend:
	cd frontend && pnpm dev

test:
	cd backend && pytest -v tests/

lint:
	cd backend && ruff check . && mypy . --ignore-missing-imports

docker-up:
	docker compose -f infra/docker-compose.yml up --build -d

docker-down:
	docker compose -f infra/docker-compose.yml down
