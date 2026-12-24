.PHONY: up down ps sync dev migrate makemigrations shell lint format check test arch-test cov css css-watch docs-check

up: ## Start PostgreSQL 17 and Redis 7 containers
	docker compose up -d

down: ## Stop infrastructure containers
	docker compose down

ps: ## Show Docker Compose service status
	docker compose ps

sync: ## Sync Python 3.12 and dependencies via uv
	uv sync

dev: ## Run Django development server
	uv run python manage.py runserver

migrate: ## Apply database migrations
	uv run python manage.py migrate

makemigrations: ## Create new database migrations
	uv run python manage.py makemigrations

shell: ## Open Django interactive shell
	uv run python manage.py shell

lint: ## Run Ruff lint and format checks
	uv run ruff check .
	uv run ruff format --check .

format: ## Auto-fix lint issues and format code with Ruff
	uv run ruff check --fix .
	uv run ruff format .

check: lint ## Run full static + Django system checks
	uv run python manage.py check

test: ## Run pytest test suite
	uv run pytest

arch-test: ## Run AST architecture boundary guardrails
	uv run pytest tests/test_architecture.py

cov: ## Run pytest with coverage report
	uv run pytest --cov=config --cov=apps --cov-report=term-missing

css: ## Build Tailwind CSS v4 + DaisyUI v5 and sync vendored HTMX/Alpine
	cd frontend && npm run build

css-watch: ## Watch Tailwind CSS v4 changes during development
	cd frontend && npm run watch:css

docs-check: ## Validate static docs syntax and links
	node --check docs/assets/site.js
