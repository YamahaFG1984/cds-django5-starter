# 03 · Architecture Decision Records (ADR-001 to ADR-012)

> Concise summary of all decided trade-offs from `docs/arch-adr.html`.
> Reviewers (human or AI): treat these as settled baseline decisions unless a concrete bug or requirement change invalidates them.

| ID | Decision | Rejected Alternatives | Key Rationale |
| :--- | :--- | :--- | :--- |
| **ADR-001** | Python 3.12 + Django 5.2 LTS + `uv` | Poetry, pip-tools, system Python 3.9 | Django 5.2 is LTS (supported through Apr 2028); `uv` manages Python 3.12 + `pyproject.toml`/`uv.lock` with millisecond speed. |
| **ADR-002** | Custom DaisyUI+HTMX admin UI; keep `/admin/` for superuser fallback | Heavy Django Admin themes (Unfold/Jazzmin) | Avoids brittle template overrides across Django upgrades while retaining `/admin/` as an emergency DB tool. |
| **ADR-003** | HAT stack (Django SSR + HTMX 2 + Alpine.js 3 + DaisyUI v5) | Vue/React SPA + DRF | Single source of truth in Python (validation/auth/rendering); SPA-like UX without dual-stack overhead. Future APIs use `/api/v1/`. |
| **ADR-004** | Local `@tailwindcss/cli` build + vendored HTMX/Alpine in `static/vendor/` | Play CDN, Vite | Zero Node.js runtime dependency in production; 100% offline/intranet-capable; clean CSS tree-shaking. |
| **ADR-005** | Lightweight RBAC (`Role` -> native `auth.Permission` + Redis cache), no mandatory multi-tenancy | Custom perm tables, mandatory `tenant_id` | Reuses Django's native `has_perm()` and model permissions; keeps single-tenant business schemas unencumbered. |
| **ADR-006** | Django 5 native `django.core.cache.backends.redis.RedisCache` | `django-redis` | Built-in first-party backend with `redis-py` pooling; zero third-party cache upgrade lag; explicit key invalidation (no `KEYS *`). |
| **ADR-007** | Thin Views + Forms + `services.py` (writes) + `selectors.py` (reads) | Fat Views, heavy Java-style Repository DDD | Preserves Django ORM power while keeping transactions/audits reusable; `services.py` never accepts `HttpRequest` (Celery/API seam). |
| **ADR-008** | Declarative `MenuRegistry` & `DashboardWidgetRegistry` via `autodiscover_modules` | Hardcoded sidebar templates, DB-stored menu tables | Code-as-menu stays versioned, testable, and self-cleaning when an app is deleted; visibility driven by RBAC permission codenames. |
| **ADR-009** | Explicit `record_audit()` in `services.py` + `contextvars` request metadata | Global `post_save`/`post_delete` signals | Avoids silent signal blind spots (`update()`/M2M) and test-fixture noise; captures business intent and masks secrets. |
| **ADR-010** | `ruff` + `pytest-django` + `factory-boy` + `settings/test.py` + AST architecture test | Black+Flake8+isort, manual code-review-only boundaries | Single ultra-fast linter/formatter; executable AST boundary enforcement prevents architectural drift. |
| **ADR-011** | `BigAutoField` PK + opt-in `PublicIDModel`, `USE_TZ=True`, `USE_I18N=True`, Django 5 `STORAGES` | Universal UUIDv4 PKs, retrofitting TZ/S3 later | Prevents PG B-Tree fragmentation while mitigating IDOR where needed; eliminates expensive post-launch TZ/storage migrations. |
| **ADR-012** | Lightweight `apps.sysconfig` (DictType/DictItem + typed SystemSetting) & streaming CSV export in `BaseCRUDMixin` | Hardcoded enums, `.env` restarts for ops tweaks, in-memory Excel export | High-frequency admin capability with zero business coupling; `StreamingHttpResponse` + formula escaping prevents OOM and CSV injection. |
