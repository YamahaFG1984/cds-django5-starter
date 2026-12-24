.PHONY: up down ps sync dev migrate makemigrations shell lint format check test cov docs-check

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

cov: ## Run pytest with coverage report
	uv run pytest --cov=config --cov=apps --cov-report=term-missing

docs-check: ## Validate static docs syntax and links
	node --check docs/assets/site.js
