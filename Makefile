.PHONY: up down ps sync dev migrate makemigrations shell lint format check deploy-check test arch-test cov css css-watch docker-build docs-check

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

deploy-check: ## Run Django production deployment security audit
	DJANGO_SETTINGS_MODULE=config.settings.production \
	DJANGO_SECRET_KEY="$$(uv run python -c 'import secrets; print(secrets.token_urlsafe(50))')" \
	DJANGO_ALLOWED_HOSTS="admin.example.com" \
	uv run python manage.py check --deploy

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

docker-build: ## Build production multi-stage Docker image
	docker build -t cds-django5-starter:v1.0.0 .

docs-check: ## Validate static docs syntax, links, and AI spec integrity
	node --check static/js/app.js
	node --check docs/assets/site.js
	uv run python scripts/check_docs.py
